// Every shot of real gameplay: which scene, which recorded line drives it, what happens, and where the camera goes.
// cam: [position, target, lens in degrees] at the start and the end. do: [second, method, ...arguments] on the game's World.
// end: [how the scene ends, when]. dash: when the two of them start and stop running. alone: without the others in the scene.
export const SHOTS = {
  gallery: { level: 'corridor', s: 3, cam: [[[-9.5, 1.5, 5.6], [-5.5, 1.25, -1.2], 34], [[-6.4, 1.38, 5.2], [-2.4, 1.2, -1.2], 34]] },
  guard: { level: 'sleeping', s: 3, cam: [[[0.9, 1.35, 2.9], [-0.5, 1.15, -1.5], 26], [[0.55, 1.25, 1.7], [-0.52, 1.18, -1.5], 26]] },
  mithu: { level: 'sleeping', s: 4.2, cam: [[[-2.6, 1.5, 3.2], [-3.3, 1.22, 0.3], 24], [[-3.0, 1.45, 2.5], [-3.45, 1.3, 0.3], 20]] },
  shout: { level: 'distraction', voice: 'distraction-hindi', s: 4.2, cam: [[[-1.4, 1.8, 7.6], [-1.0, 1.45, -0.4], 32], [[0.2, 1.7, 7.2], [0.1, 1.4, -0.4], 32]] },
  laugh: { level: 'party', voice: 'party-punjabi', s: 3.2, cam: [[[0.2, 1.7, 6.2], [-0.2, 1.25, -0.6], 30], [[-0.3, 1.5, 4.6], [-0.35, 1.2, -0.6], 30]] },
  ghost: { level: 'ghost', voice: 'ghost-marathi', end: ['success', 3.95], s: 6.2, cam: [[[0.6, 1.6, 7.0], [0.2, 1.35, -0.8], 30], [[0.3, 1.5, 7.0], [0.2, 1.3, -0.8], 34]] },
  lock: { level: 'code', voice: 'code-punjabi', s: 3.2, cam: [[[1.5, 1.6, 3.2], [1.3, 1.35, -2], 30], [[1.75, 1.55, 1.0], [1.85, 1.48, -2], 28]], do: [[0.9, 'lock', '4715']] },
  run: { level: 'crossing', voice: 'distraction-kannada', s: 3.2, dash: [0.1, 2.5], linear: true, cam: [[[-2.2, 1.4, 6.0], [-1.6, 1.35, -0.4], 32], [[2.0, 1.4, 6.0], [2.2, 1.35, -0.4], 32]] },
  caught: { level: 'sleeping', s: 4, cam: [[[0.3, 1.35, 3.0], [-0.5, 1.2, -1.5], 28], [[-0.8, 1.5, 3.3], [-0.55, 1.5, -1.3], 30]], do: [[0.7, 'guard', 0, 'stirring'], [2.0, 'guard', 0, 'awake']] },
  moon: { level: 'signal', voice: 'signal-gujarati', s: 3, cam: [[[0.6, 1.5, 6.2], [0, 1.4, -0.6], 30], [[1.0, 1.5, 5.2], [0.4, 1.35, -0.6], 30]] },
  village: { level: 'banyan', s: 2, cam: [[[-1.5, 1.5, 7.5], [0, 1.5, -0.8], 34], [[0.5, 1.5, 6.6], [0.2, 1.5, -0.8], 34]] },
  dawn: { level: 'sunrise', s: 2, end: ['success', 0], cam: [[[0, 1.6, 8.2], [-0.4, 1.4, -0.6], 32], [[0, 1.5, 7.2], [-0.4, 1.35, -0.6], 32]] },
  perch: { level: 'merchant', alone: true, s: 7.5, cam: [[[0.35, 2.2, 1.75], [0.12, 2.17, -1.2], 30], [[0.25, 2.2, 1.35], [0.06, 2.15, -1.2], 30]], do: [[4, 'talk', 'mithu', 'happy'], [5.0, 'talk', null]] },
};
