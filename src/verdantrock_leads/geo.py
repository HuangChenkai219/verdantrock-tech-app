"""Licensed administrative boundaries from geoBoundaries gbOpen."""
from dataclasses import dataclass
import requests
from shapely.geometry import Point, shape
from shapely.geometry.base import BaseGeometry
from .config import Country, Region


@dataclass(frozen=True)
class Boundary:
    geometry: BaseGeometry
    source_url: str
    license: str
    boundary_id: str

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return self.geometry.bounds

    def contains(self, longitude: float, latitude: float) -> bool:
        return self.geometry.covers(Point(longitude, latitude))


def fetch_boundary(country: Country, region: Region, timeout: int, user_agent: str) -> Boundary:
    from .multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if region.boundary_provider != "geoboundaries_gbopen":
        raise ValueError(f"Unsupported boundary provider: {region.boundary_provider}")
    url = f"https://www.geoboundaries.org/api/current/gbOpen/{country.iso3}/{region.admin_level}/"
    session = requests.Session()
    headers = {"User-Agent": user_agent}
    response = session.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    metadata = response.json()
    license_name = metadata.get("boundaryLicense", "")
    if not any(token in license_name.upper() for token in ("CC", "CREATIVE COMMONS", "OPEN DATABASE LICENSE")):
        raise ValueError(f"Unexpected boundary license: {license_name}")
    geo_url = metadata.get("simplifiedGeometryGeoJSON") or metadata.get("gjDownloadURL")
    if not geo_url or not geo_url.startswith("https://"):
        raise ValueError("Boundary GeoJSON URL unavailable")
    response = session.get(geo_url, headers=headers, timeout=timeout)
    response.raise_for_status()
    features = response.json().get("features", [])
    wanted = {x.casefold().strip() for x in region.boundary_names}
    matches = [feature for feature in features if any(
        str(feature.get("properties", {}).get(key, "")).casefold().strip() in wanted
        for key in ("shapeName", "shapeNameEn", "ADM1_EN", "name")
    )]
    if len(matches) != 1:
        names = [x.get("properties", {}).get("shapeName") for x in features]
        raise ValueError(f"Expected one boundary for {region.name}; found {len(matches)}. Available: {names}")
    geometry = shape(matches[0]["geometry"])
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Invalid boundary geometry")
    return Boundary(geometry=geometry, source_url=geo_url, license=license_name,
                    boundary_id=metadata.get("boundaryID", "unknown"))
