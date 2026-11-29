import type {Coordinates, MapPolygons} from './src/api/place-map';

export function readSgBasemap(asset?: URL): MapPolygons | null;
export function readSgRoads(asset?: URL): readonly (readonly Coordinates[])[] | null;
