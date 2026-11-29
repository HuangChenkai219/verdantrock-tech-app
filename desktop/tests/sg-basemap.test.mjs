import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import test from 'node:test';
import {decodeSgBasemap, readSgBasemap, sgBasemapAsset, sgBasemapSha256} from '../local-sg-basemap.mjs';
import {basemapPath, locationClusters, moveBounds, singaporeBounds} from '../src/api/place-map.ts';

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
