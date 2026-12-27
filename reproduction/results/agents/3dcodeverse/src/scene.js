// A hand-authored test for 3DCodeVerse scene_threejs. Distances are in metres.
// A teal teapot rests on a round trivet, left of a red cup on a saucer.
export function createScene({ THREE: T }) {
  const scene = new T.Scene()
  const still = new T.Group()
  still.name = 'tea_service'
  still.userData.c3d_zone = true
  scene.add(still)

  function asset(name, x, y, z) {
    const group = new T.Group()
    group.name = name
    group.position.set(x, y, z)
    still.add(group)
    return group
  }
  const material = (color, roughness = 0.35) =>
    new T.MeshStandardMaterial({ color, roughness, side: T.DoubleSide })
  function mesh(group, name, geometry, surface, x = 0, y = 0, z = 0) {
    const m = new T.Mesh(geometry, surface)
    m.name = name
    m.position.set(x, y, z)
    m.castShadow = m.receiveShadow = true
    group.add(m)
    return m
  }
  function lathe(group, name, outline, finish) {
    const path = outline.map(([r, y]) => new T.Vector2(r / 1000, y / 1000))
    return mesh(group, name, new T.LatheGeometry(path, 96), finish)
  }
  function trim(group, radius, y, finish, wire = 0.0012) {
    const ring = new T.TorusGeometry(radius, wire, 12, 96)
    mesh(group, 'trim', ring, finish, 0, y).rotation.x = Math.PI / 2
  }
  const teal = material(0x087675), darkTeal = material(0x004042)
  const cream = material(0xffedca), cherry = material(0xd84522)
  const oak = material(0xc17c3d, 0.64), walnut = material(0x5d321f, 0.53)
  const brass = material(0xf2b963, 0.3)
  brass.metalness = 0.27

  const trivet = asset('trivet', -0.095, 0, -0.02)
  lathe(trivet, 'oak', [[0,0],[123,0],[127,3],[127,14],[125,16],[0,16]], oak)
  trim(trivet, 0.127, 0.006, walnut)
  const pot = asset('teapot', -0.095, 0.016, -0.02)
  lathe(pot, 'body', [[0,0],[62,0],[65,4],[65,8],[85,17],[100,36],[106,59],
    [104,78],[96,95],[83,109],[68,116],[64,120],[64,125],[0,125]], teal)
  trim(pot, 0.064, 0.005, darkTeal, 0.002)
  trim(pot, 0.064, 0.123, brass)
  lathe(pot, 'lid', [[0,125],[65,125],[66,128],[64,131],[48,137],[19,141],[0,141]], darkTeal)
  lathe(pot, 'knob', [[0,141],[10,141],[14,153],[13,156],[0,156]], oak)
  const spout = lathe(pot, 'spout', [[33,0],[25,35],[12,87],[12,107],
    [10,108],[8,106],[9,86],[16,35],[26,0]], teal)
  spout.position.set(-0.081, 0.055, 0)
  spout.rotation.z = 0.92
  const handle = new T.TorusGeometry(0.095, 0.008, 18, 100, Math.PI)
  mesh(pot, 'arch', handle, walnut, 0, 0.106)
  for (const sign of [-1, 1]) {
    const pin = new T.CylinderGeometry(0.009, 0.010, 0.022, 32)
    mesh(pot, 'pin', pin, brass, sign * 0.095, 0.099).rotation.x = Math.PI / 2
  }
  const grip = mesh(pot, 'grip', new T.TorusGeometry(0.095, 0.012, 16, 64, 1.35), oak, 0, 0.106)
  grip.rotation.z = (Math.PI - 1.35) / 2
  pot.rotation.y = 0.19

  const saucer = asset('saucer', 0.118, 0, 0.060)
  lathe(saucer, 'dish', [[0,0],[55,0],[56,4],[80,8],[86,15],[85,18],
    [81,18],[76,13],[56,8],[0,8]], cream)
  trim(saucer, 0.083, 0.018, cherry)
  const cup = asset('cup', 0.118, 0.008, 0.060)
  lathe(cup, 'bowl', [[0,0],[35,0],[37,6],[44,12],[48,22],[50,66],
    [49,68],[46,68],[44,22],[37,12],[0,11]], cherry)
  trim(cup, 0.048, 0.068, cream, 0.002)
  const ear = new T.CatmullRomCurve3([[48,56],[61,56],[72,48],[72,31],[60,18],[44,17]]
    .map(([x,y]) => new T.Vector3(x/1000, y/1000, 0)))
  mesh(cup, 'handle', new T.TubeGeometry(ear, 56, 0.005, 18), cherry)
  lathe(cup, 'tea', [[0,59],[46,59],[46,60],[0,60]], material(0x5f220b, 0.21))
  cup.rotation.y = -0.24

  const floor = mesh(scene, 'ground', new T.PlaneGeometry(30, 30), material(0xe6ceaa, 0.88))
  floor.rotation.x = -Math.PI / 2
  floor.castShadow = false
  scene.background = new T.Color(0xe6ceaa)
  scene.add(new T.HemisphereLight(0xfff6e6, 0xc39f88, 1.6))
  const sun = new T.DirectionalLight(0xfff1cd, 2.45)
  sun.position.set(-0.55, 0.9, 0.57)
  sun.castShadow = true
  Object.assign(sun.shadow.camera, { left: -0.55, right: 0.55, top: 0.55, bottom: -0.55, near: 0.1, far: 3 })
  sun.shadow.mapSize.set(1024, 1024)
  sun.shadow.radius = 4
  sun.shadow.normalBias = 0.00065
  sun.shadow.bias = -0.00015
  scene.add(sun)
  const rim = new T.DirectionalLight(0xc9e7ff, 1.3)
  rim.position.set(0.2, 0.45, -0.7)
  scene.add(rim)
  return { scene, cameras: [
    { name: 'table', position: [0.035,0.316,0.8], lookAt: [-0.024,0.095,0], fov: 22 },
    { name: 'above', position: [-0.20,0.775,0.38], lookAt: [-0.033,0.056,0], fov: 25 }
  ], update() {} }
}
