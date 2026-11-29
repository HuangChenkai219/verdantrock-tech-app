import type {LeadDto} from './contracts.ts';

export type Coordinates = [longitude: number, latitude: number];
export type MapBounds = [west: number, south: number, east: number, north: number];
export type MapViewport = {width: number; height: number};
export type MapPolygons = readonly (readonly (readonly Coordinates[])[])[];
export interface MapPoint {
  id: string;
  coordinates: Coordinates;
}

export function isCoordinate(x: unknown, y: unknown): x is number {
  return typeof x === 'number' && typeof y === 'number' && Number.isFinite(x) && Number.isFinite(y)
    && x >= -180 && x <= 180 && y >= -90 && y <= 90;
}

/** Only the server's licensed HTTP projection may reach this component. */
export function point(row:Pick<LeadDto,'geometry'>):Coordinates|null{
 const g=row.geometry as {type?:unknown;coordinates?:unknown}|null;
 if(g?.type!=='Point'||!Array.isArray(g.coordinates)||g.coordinates.length!==2)return null;
 const [x,y]=g.coordinates;
 return isCoordinate(x,y)?[x,y]:null;
}

export const singaporeBounds: MapBounds = [103.55, 1.17, 104.1, 1.49];

export function fitBounds(points: readonly MapPoint[]): MapBounds {
  if (!points.length) return [-180, -90, 180, 90];
  const x = points.map(({coordinates}) => coordinates[0]);
  const y = points.map(({coordinates}) => coordinates[1]);
  const west = Math.min(...x), east = Math.max(...x), south = Math.min(...y), north = Math.max(...y);
  const horizontal = Math.max((east - west) * 0.12, 0.003);
  const vertical = Math.max((north - south) * 0.12, 0.003);
  return [Math.max(-180, west - horizontal), Math.max(-90, south - vertical),
    Math.min(180, east + horizontal), Math.min(90, north + vertical)];
}

export function moveBounds(bounds: MapBounds, x: number, y: number, zoom = 1): MapBounds {
  const [west, south, east, north] = bounds;
  const width = Math.min(360, Math.max(0.0002, (east - west) * zoom));
  const height = Math.min(180, Math.max(0.0002, (north - south) * zoom));
  const centerX = (west + east) / 2 + (east - west) * x;
  const centerY = (south + north) / 2 + (north - south) * y;
  const left = Math.min(180 - width, Math.max(-180, centerX - width / 2));
  const bottom = Math.min(90 - height, Math.max(-90, centerY - height / 2));
  return [left, bottom, left + width, bottom + height];
}

function viewportPoint(coordinates: Coordinates, bounds: MapBounds, size: MapViewport) {
  const [longitude, latitude] = coordinates;
  const [west, south, east, north] = bounds;
  return [(longitude - west) / (east - west) * size.width,
    (north - latitude) / (north - south) * size.height] as const;
}

export function basemapPath(polygons: MapPolygons, bounds: MapBounds, size: MapViewport): string {
  return polygons.flatMap(polygon => polygon.map(ring => ring.map((point, index) => {
    const [x, y] = viewportPoint(point, bounds, size);
    return `${index === 0 ? 'M' : 'L'}${x.toFixed(2)} ${y.toFixed(2)}`;
  }).join('') + 'Z')).join('');
}

export function roadPath(lines: readonly (readonly Coordinates[])[], bounds: MapBounds, size: MapViewport): string {
  const [west,south,east,north] = bounds;
  return lines.filter(line => ![line.every(p=>p[0]<west),line.every(p=>p[0]>east),
    line.every(p=>p[1]<south),line.every(p=>p[1]>north)].some(Boolean)).map(line => line.map((position,index) => {
      const [x,y] = viewportPoint(position,bounds,size);
      return `${index===0?'M':'L'}${x.toFixed(1)} ${y.toFixed(1)}`;
    }).join('')).join('');
}

export function locationClusters<T extends MapPoint>(points: readonly T[], bounds: MapBounds, size: MapViewport) {
  const [west, south, east, north] = bounds;
  const clusters = new Map<string, {key: string; x: number; y: number; items: T[]}>();
  if (!size.width || !size.height) return [];
  for (const item of points) {
    const [longitude, latitude] = item.coordinates;
    if (longitude < west || longitude > east || latitude < south || latitude > north) continue;
    const [x, y] = viewportPoint(item.coordinates, bounds, size);
    const key = `${Math.floor(x / 44)}:${Math.floor(y / 44)}`;
    const cluster = clusters.get(key);
    if (cluster) {
      cluster.x += x;
      cluster.y += y;
      cluster.items.push(item);
    } else {
      clusters.set(key, {key, x, y, items: [item]});
    }
  }
  return [...clusters.values()].map(cluster => ({...cluster, x: cluster.x / cluster.items.length,
    y: cluster.y / cluster.items.length}));
}
