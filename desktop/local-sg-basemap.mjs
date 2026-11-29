// Build-time only. The pinned, untracked geography asset is never requested by the WebView.
import {createHash} from 'node:crypto';
import {closeSync, fstatSync, lstatSync, openSync, readSync} from 'node:fs';

export const sgBasemapSha256 = '6fb7167628e77df86aebbc75ec7f93199e85e452f35ac2f9a71d1bec7aa69be3';
export const sgBasemapAsset = new URL('../data/geography/5fc98424-0388-5a16-bba1-2b5dc04e5fb5_6fb7167628e77df8.json', import.meta.url);

export function decodeSgBasemap(bytes) {
  if (bytes.length > 64 * 1024 || createHash('sha256').update(bytes).digest('hex') !== sgBasemapSha256) return null;
  let geometry;
  try { geometry = JSON.parse(bytes.toString('utf8')); } catch { return null; }
  if (geometry?.type !== 'MultiPolygon' || !Array.isArray(geometry.coordinates) || !geometry.coordinates.length) return null;
  let count = 0;
  for (const polygon of geometry.coordinates) {
    if (!Array.isArray(polygon) || !polygon.length) return null;
    for (const ring of polygon) {
      if (!Array.isArray(ring) || ring.length < 4) return null;
      count += ring.length;
      if (count > 2_000) return null;
      for (const point of ring) {
        if (!Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite)) return null;
        const [longitude, latitude] = point;
        if (longitude < 103.55 || longitude > 104.10 || latitude < 1.17 || latitude > 1.49) return null;
      }
      const [firstX, firstY] = ring[0], [lastX, lastY] = ring[ring.length - 1];
      if (firstX !== lastX || firstY !== lastY) return null;
    }
  }
  return geometry.coordinates;
}

export function readSgBasemap(asset = sgBasemapAsset) {
  let descriptor;
  try {
    if (!lstatSync(asset).isFile()) return null;
    descriptor = openSync(asset, 'r');
    const file = fstatSync(descriptor);
    if (!file.isFile() || file.size < 1 || file.size > 64 * 1024) return null;
    const bytes = Buffer.alloc(file.size + 1);
    let length = 0;
    while (length < bytes.length) {
      const remaining = readSync(descriptor, bytes, length, bytes.length - length, null);
      if (!remaining) break;
      length += remaining;
    }
    return length === file.size ? decodeSgBasemap(bytes.subarray(0, length)) : null;
  } catch {
    return null;
  } finally {
    if (descriptor !== undefined) closeSync(descriptor);
  }
}

export const sgRoadAsset = new URL('../data/geography/sg-osm-roads.json', import.meta.url);

export function readSgRoads(asset = sgRoadAsset) {
  let descriptor;
  try {
    if (!lstatSync(asset).isFile()) return null;
    descriptor = openSync(asset, 'r');
    const file = fstatSync(descriptor);
    if (!file.isFile() || file.nlink !== 1 || file.size < 1 || file.size > 3 * 1024 * 1024) return null;
    const bytes = Buffer.alloc(file.size + 1);
    let length = 0;
    while (length < bytes.length) {
      const remaining = readSync(descriptor, bytes, length, bytes.length - length, null);
      if (!remaining) break;
      length += remaining;
    }
    if (length !== file.size) return null;
    const data = JSON.parse(bytes.subarray(0, length).toString('utf8'));
    if (data?.schema !== 'sg-osm-roads.v1' || data.license !== 'ODbL-1.0' || data.synthetic !== false
      || !/^[a-f0-9]{64}$/.test(data.source_sha256) || typeof data.source_version !== 'string'
      || !/^https:\/\/download2?\.bbbike\.org\/osm\/bbbike\/Singapore\/Singapore\.osm\.pbf$/.test(data.source_url)
      || !Array.isArray(data.lines) || !data.lines.length || data.lines.length > 16_000) return null;
    let vertices = 0;
    for (const line of data.lines) {
      if (!Array.isArray(line) || line.length < 2) return null;
      vertices += line.length;
      if (vertices > 100_000) return null;
      for (const point of line) {
        if (!Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite)
          || point[0] < 103.55 || point[0] > 104.10 || point[1] < 1.17 || point[1] > 1.49) return null;
      }
    }
    return data.lines;
  } catch { return null; }
  finally { if (descriptor !== undefined) closeSync(descriptor); }
}
