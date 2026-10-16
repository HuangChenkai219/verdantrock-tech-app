"""Source adapters. Overture is the only live provider in phase one."""
from abc import ABC, abstractmethod
from collections.abc import Iterator
import requests
import pyarrow.dataset as ds
import pyarrow.compute as pc
import pyarrow.fs as fs
from .models import PlaceRecord


PLACE_COLUMNS = ["id", "version", "names", "basic_category", "taxonomy", "confidence",
                 "websites", "emails", "phones", "addresses", "sources", "bbox", "operating_status"]
PLACE_DISCOVERY_COLUMNS = ['id','version','names','basic_category','taxonomy','addresses','sources','bbox','operating_status']
STAC_URL = "https://stac.overturemaps.org/catalog.json"


class ProviderAdapter(ABC):
    @abstractmethod
    def version(self) -> str: ...

    @abstractmethod
    def iter_places(self, bbox: tuple[float, float, float, float], country_code: str,
                    region: str, limit: int, batch_size: int, max_read_mb: int) -> Iterator[PlaceRecord]: ...


def _first(values):
    return values[0] if isinstance(values, list) and values else None


class OvertureAdapter(ProviderAdapter):
    def __init__(self, timeout: int = 30, user_agent: str = "VerdantRockLeads/0.1",
                 release: str | None = None, profile: str = 'legacy'):
        if profile not in {'legacy','minimal_map'}:
            raise ValueError('Unknown Overture projection profile')
        self.timeout = timeout
        self.user_agent = user_agent
        self._version: str | None = release
        self.invalid_records = 0
        self.scanned_records = 0
        self.decoded_bytes = 0
        self.exhausted = False
        self.limit_reached = False
        self.columns = list(PLACE_DISCOVERY_COLUMNS if profile == 'minimal_map' else PLACE_COLUMNS)

    def version(self) -> str:
        if self._version is None:
            response = requests.get(STAC_URL, headers={"User-Agent": self.user_agent}, timeout=self.timeout)
            response.raise_for_status()
            value = response.json().get("latest")
            if not isinstance(value, str) or not value:
                raise ValueError("STAC latest release missing")
            self._version = value
        return self._version

    def iter_places(self, bbox: tuple[float, float, float, float], country_code: str,
                    region: str, limit: int, batch_size: int, max_read_mb: int) -> Iterator[PlaceRecord]:
        self.invalid_records = 0
        self.scanned_records = 0
        self.decoded_bytes = 0
        self.exhausted = False
        self.limit_reached = False
        west, south, east, north = bbox
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("Invalid bounding box")
        release = self.version()
        path = f"overturemaps-us-west-2/release/{release}/theme=places/type=place/"
        filesystem = fs.S3FileSystem(anonymous=True, region="us-west-2",
                                     connect_timeout=self.timeout, request_timeout=self.timeout)
        dataset = ds.dataset(path, filesystem=filesystem, format="parquet")
        missing = set(self.columns) - set(dataset.schema.names)
        if missing:
            raise ValueError(f"Overture schema changed; missing fields: {sorted(missing)}")
        spatial_filter = ((pc.field("bbox", "xmin") <= east) & (pc.field("bbox", "xmax") >= west)
                          & (pc.field("bbox", "ymin") <= north) & (pc.field("bbox", "ymax") >= south))
        scanner = dataset.scanner(columns=self.columns, filter=spatial_filter, batch_size=batch_size)
        seen = 0
        decoded_bytes = 0
        for batch in scanner.to_batches():
            decoded_bytes += batch.nbytes
            self.decoded_bytes = decoded_bytes
            if decoded_bytes > max_read_mb * 1024 * 1024:
                raise RuntimeError("Decoded Overture data exceeded max_read_mb")
            for raw in batch.to_pylist():
                if seen >= limit:
                    self.limit_reached = True
                    return
                seen += 1
                self.scanned_records = seen
                try:
                    record = adapt_overture(raw, release, country_code, region)
                    if record is not None:
                        yield record
                    else:
                        self.invalid_records += 1
                except (ValueError, TypeError, KeyError):
                    self.invalid_records += 1
                    continue
        self.exhausted = True


def adapt_overture(raw: dict, release: str, country_code: str, region: str) -> PlaceRecord | None:
    """Map v2 place columns into the provider-neutral record without inventing fields."""
    names = raw.get("names") or {}
    name = names.get("primary") if isinstance(names, dict) else None
    if not name or not raw.get("id"):
        return None
    bbox = raw.get("bbox") or {}
    lon = bbox.get("xmin")
    lat = bbox.get("ymin")
    if lon is None or lat is None:
        return None
    taxonomy = raw.get("taxonomy") or {}
    categories = []
    if isinstance(taxonomy, dict):
        categories = list(taxonomy.get("hierarchy") or [])
        categories.extend(taxonomy.get("alternates") or [])
        if taxonomy.get("primary"):
            categories.append(taxonomy["primary"])
    addresses = raw.get("addresses") or []
    address_obj = _first(addresses) or {}
    if not isinstance(address_obj, dict):
        address_obj = {}
    freeform = address_obj.get("freeform")
    source = _first(raw.get("sources") or []) or {}
    if not isinstance(source, dict):
        source = {}
    dataset = source.get("dataset")
    license_name = source.get("license")
    source_metadata = [item for item in (raw.get("sources") or []) if isinstance(item, dict)]
    website = _first(raw.get("websites") or [])
    return PlaceRecord(source_provider="overture", source_record_id=str(raw["id"]),
                       source_version=release, source_dataset=dataset, source_license=license_name,
                       source_url=f"https://explore.overturemaps.org/?id={raw['id']}",
                       company_name=str(name), country_code=country_code, region=region,
                       city=address_obj.get("locality"), address=freeform,
                       latitude=float(lat), longitude=float(lon), website=website,
                       phone=_first(raw.get("phones") or []), email=_first(raw.get("emails") or []),
                       basic_category=raw.get("basic_category"), taxonomy=list(dict.fromkeys(categories)),
                       confidence=raw.get("confidence"), source_metadata=source_metadata,
                       source_updated_at=source.get("update_time"),
                       operating_status=raw.get("operating_status"))
