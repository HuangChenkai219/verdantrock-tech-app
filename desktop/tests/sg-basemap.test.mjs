import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import test from 'node:test';
import {decodeSgBasemap, readSgBasemap, readSgRoads, sgBasemapAsset, sgBasemapSha256, sgRoadAsset} from '../local-sg-basemap.mjs';
import {basemapPath, locationClusters, moveBounds, roadPath, singaporeBounds} from '../src/api/place-map.ts';

test('offline Singapore layer matches the approved geography catalogue', {skip: !existsSync(sgBasemapAsset)}, () => {
  const catalogue = readFileSync(new URL('../../config/global_catalog.yaml', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const assetName = sgBasemapAsset.pathname.split('/').at(-1);
  assert.ok(catalogue.includes(`geometry_path: data\\geography\\${assetName}\n`));
  assert.ok(catalogue.includes(`geometry_sha256: ${sgBasemapSha256}\n`));
  const polygons = readSgBasemap();
  assert.ok(polygons.length > 1);
  const bytes = readFileSync(sgBasemapAsset);
  bytes[0] ^= 1;
  assert.equal(decodeSgBasemap(bytes), null);
  assert.equal(readSgBasemap(new URL('./missing-basemap.json', import.meta.url)), null);
});

test('road paths preserve open lines and exclude geometry outside the viewport', () => {
  const area = [103.8, 1.2, 103.9, 1.4];
  const lines = [[[103.85, 1.3], [103.88, 1.33]], [[103.60, 1.2], [103.65, 1.25]]];
  const path = roadPath(lines, area, {width: 100, height: 100});
  assert.equal(path, 'M50.0 50.0L80.0 35.0');
  assert.equal(readSgRoads(new URL('./missing-roads.json', import.meta.url)), null);
});

test('the received local road asset passes the build reader', {skip: !existsSync(sgRoadAsset)}, () => {
  const data=readSgRoads();
  assert.ok(data.length>0 && data.length<=6500);
  assert.ok(data.every(line=>line.length>=2));
});

test('boundary and pins use the same projection when the viewport changes', () => {
  const size = {width: 660, height: 345};
  const point = [103.82, 1.35];
  const polygons = [[[point, [103.83, 1.35], [103.83, 1.36], point]]];
  for (const area of [singaporeBounds, moveBounds(singaporeBounds, .12, .08, .8)]) {
    const [cluster] = locationClusters([{id: 'place', coordinates: point}], area, size);
    const path = basemapPath(polygons, area, size);
    assert.ok(path.startsWith(`M${cluster.x.toFixed(2)} ${cluster.y.toFixed(2)}`));
    assert.ok(path.endsWith('Z'));
  }
});
