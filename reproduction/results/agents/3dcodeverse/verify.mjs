// Additional controls for this example, independent of the paper's scores.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import * as THREE from 'three'
import { createScene } from './src/scene.js'
import { placementTable } from '../../../agents/3dcodeverse/harness/runtime_js/lib/host_placement.mjs'

const load = (file) => JSON.parse(readFileSync(new URL(file, import.meta.url)))
const probe = load('probe.json')
const render = load('metrics.json')
assert.ok(probe.ok && probe.shader_report.ok && render.ok)
assert.equal(probe.gpu, false)
assert.equal(render.gpu, false)
assert.equal(render.views.length, 2)
assert.equal(render.camera_checks.length, 2)
for (const c of render.camera_checks) {
  assert.ok(!c.camera_in_geometry && c.content_frac > 0.1 && c.lum_std > 0.05)
}

const place = probe.census.placement
const expected = {trivet: 'ground', saucer: 'ground', teapot: 'trivet', cup: 'saucer'}
assert.equal(place.checked, Object.keys(expected).length)
assert.ok(!place.truncated && !place.interpenetrations.length)
for (const [name, support] of Object.entries(expected)) {
  const row = place.assets.find(r => r.name === name)
  assert.equal(row.support, support)
  assert.ok(row.supported && !row.floating && row.sunk_m === 0 && row.ground_gap_m === 0)
}

// Project actual vertices using the same perspective parameters as the host.
const { scene } = createScene({ THREE })
scene.updateMatrixWorld(true)
const cup = scene.getObjectByName('cup')
const pot = scene.getObjectByName('teapot')
const projection = {}
for (const view of render.views) {
  const png = readFileSync(new URL(view.path, import.meta.url))
  const width = png.readUInt32BE(16), height = png.readUInt32BE(20)
  assert.deepEqual([width, height], [1152, 648])
  const camera = new THREE.PerspectiveCamera(view.fov, width / height, 0.05, 1000)
  camera.position.set(...view.position)
  camera.lookAt(...view.lookAt)
  camera.updateMatrixWorld(true)
  function bounds(root) {
    const box = new THREE.Box3(), point = new THREE.Vector3()
    root.traverse(mesh => {
      if (!mesh.isMesh) return
      const pos = mesh.geometry.attributes.position
      for (let i = 0; i < pos.count; i++) {
        point.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld).project(camera)
        box.expandByPoint(point)
      }
    })
    assert.ok(box.min.toArray().every(v => v >= -1) && box.max.toArray().every(v => v <= 1))
    return [Math.floor((box.min.x+1)*width/2), Math.floor((1-box.max.y)*height/2),
            Math.ceil((box.max.x+1)*width/2), Math.ceil((1-box.min.y)*height/2)]
  }
  const left = bounds(pot), right = bounds(cup)
  assert.ok(left[2] < right[0], 'teapot must be entirely left of cup')
  projection[view.name] = {teapot_xyxy_px: left, cup_xyxy_px: right, horizontal_gap_px: right[0]-left[2]}
}

// Raise just the cup to check the same official detector catches a known error.
cup.position.y += 0.12
scene.updateMatrixWorld(true)
const floating = placementTable(scene, THREE).assets.find(r => r.name === 'cup')
assert.equal(floating.floating, true)
assert.equal(floating.ground_gap_m, 0.12)
const report = {
  sample: 'Hand-authored tea service. No model inference.',
  renderer: render.renderer, support: expected, projection,
  negative_control: {cup_lift_m: 0.12, detected_gap_m: floating.ground_gap_m, flagged_floating: floating.floating}
}
writeFileSync(new URL('checks.json', import.meta.url), JSON.stringify(report, null, 2) + '\n')
console.log(JSON.stringify(report))
