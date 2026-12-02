// AudioTwin Chill: Warm Cozy Rooms + Around-The-World 3D Earth Flyover Director
import * as THREE from 'three';
import { L, T } from './core/timing.js';
import { camera } from './core/engine.js';
import { DevGuy } from './core/toon.js';
import { cozyStudio, earthFlyoverZone, createChillProp } from './core/props.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const smooth = (x) => {
  const t = Math.max(0, Math.min(1, x));
  return t * t * (3 - 2 * t);
};

export function buildShots(E) {
  const S = [];
  const CUES = [];
  const add = (o) => { S.push(o); return o; };

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#1A1423');
  scene.fog = new THREE.FogExp2('#1A1423', 0.012);

  // Warm Golden-Hour Pinterest Lighting
  scene.add(new THREE.AmbientLight('#FDE68A', 0.85));

  const keyLight = new THREE.DirectionalLight('#FFF5E4', 2.4);
  keyLight.position.set(12, 10, 8);
  keyLight.castShadow = true;
  scene.add(keyLight);

  const warmRim = new THREE.DirectionalLight('#FDBA74', 1.8);
  warmRim.position.set(-4, 6, -4);
  scene.add(warmRim);

  const emeraldRim = new THREE.DirectionalLight('#1DB954', 1.0);
  emeraldRim.position.set(24, 6, -4);
  scene.add(emeraldRim);

  // Room A (x = 0): Your Cozy Golden-Hour Room
  const roomA = cozyStudio('sunset');
  roomA.position.set(0, 0, 0);
  scene.add(roomA);

  const personA = new DevGuy({ hoodieColor: '#3A5A40', withHeadphones: true });
  personA.group.position.set(0, 0, -0.10);
  scene.add(personA.group);

  // Globe Flyover Zone (x = 12, y = 4.2, z = -2.5)
  const globeZone = earthFlyoverZone();
  scene.add(globeZone);

  // Room B (x = 24): Your Audio Twin's Cozy Late-Night Room Across the World
  const roomB = cozyStudio('midnight');
  roomB.position.set(24, 0, 0);
  scene.add(roomB);

  const personB = new DevGuy({ hoodieColor: '#9A3412', withHeadphones: true });
  personB.group.position.set(24, 0, -0.10);
  scene.add(personB.group);

  const OP = (typeof window !== 'undefined' && (window.OP || window.__OPTIONS__)) || {};
  const scriptContext = E?.script || OP.script || OP.__OPTIONS__?.script || {};
  const rawLines = scriptContext.lines || [];
  const scriptLines = rawLines.length ? rawLines : [
    { speaker: 'guide', text: 'Spotify Wrapped gave you an Audio Twin across the world.', header: 'AUDIO TWIN', prop: 'twin_card' },
    { speaker: 'guide', text: 'Comment TWIN below and I will DM you the link.', header: "COMMENT 'TWIN'", prop: 'comment_ui' }
  ];

  // Pick which shot performs the Around-The-World Globe Flyover transition
  let flyIdx = scriptLines.findIndex((l) => (l.prop || '').toLowerCase() === 'twin_globe');
  if (flyIdx < 0) {
    flyIdx = scriptLines.findIndex((l) => /twin|world|across|miles|stranger|planet/i.test(l.text || ''));
  }
  if (flyIdx <= 0 && scriptLines.length >= 4) flyIdx = 2;

  const shotProps = scriptLines.map((line, idx) => {
    const isLast = idx === scriptLines.length - 1;
    const p = createChillProp(line, scriptContext, isLast);
    p.visible = false;
    // Place prop in Room A before flyover, or Room B after flyover
    const roomOffsetX = (flyIdx >= 0 && idx > flyIdx) ? 24 : 0;
    p.position.x = roomOffsetX;
    scene.add(p);
    return p;
  });

  const cam = camera(42);

  scriptLines.forEach((ln, idx) => {
    const isFirst = idx === 0;
    const isLast = idx === scriptLines.length - 1;
    const startVal = ln.s ?? ln.start ?? L(idx);
    const lineStart = isFirst ? 0 : Math.max(0, startVal - 0.04);
    const nextLn = scriptLines[idx + 1];
    const nextStartVal = nextLn ? (nextLn.s ?? nextLn.start ?? L(idx + 1)) : T.dur;
    const lineEnd = Math.max(lineStart + 0.1, nextStartVal - 0.04);

    const isFlyShot = idx === flyIdx;
    const inRoomB = flyIdx >= 0 && idx > flyIdx;
    const roomX = inRoomB ? 24 : 0;

    add({
      id: `shot_${idx}`,
      at: lineStart,
      note: `${ln.header || 'CHILL'}${isFlyShot ? ' [GLOBE FLYOVER]' : ''}`,
      draw(lt, d, t, blit) {
        if (roomA.update) roomA.update(t);
        if (roomB.update) roomB.update(t);
        if (globeZone.update) globeZone.update(t);

        const showProp = isLast || isFirst || (!isFlyShot && ['twin_card', 'match_meter', 'twin_lock'].includes((ln.prop || '').toLowerCase()));
        shotProps.forEach((p, pIdx) => {
          if (pIdx === idx && showProp) {
            p.visible = true;
            if (p.update) p.update(t);
          } else {
            p.visible = false;
          }
        });

        const talkVal = Math.abs(Math.sin(t * 13)) * 0.75 + 0.15;
        const blinkVal = ((t + idx * 0.7) % 3.4 < 0.14) ? 1 : 0;

        // Person A talks & gestures warmly in Room A; Person B vibes with headphones in Room B!
        personA.set({ mood: 'smug', talk: (!inRoomB && !isFlyShot) ? talkVal : 0, blink: blinkVal, action: (!inRoomB && !isFlyShot) ? 'point' : 'idle' }, t);
        personA.group.rotation.z = Math.sin(t * 2.6) * 0.025;
        personA.group.position.y = Math.sin(t * 5.2) * 0.015;

        personB.set({ mood: 'happy', talk: inRoomB ? talkVal * 0.6 : 0, blink: blinkVal, action: inRoomB ? 'point' : 'idle' }, t);
        personB.group.rotation.z = Math.sin(t * 4.4) * 0.045;
        personB.group.position.y = Math.sin(t * 8.8) * 0.02;

        const progress = Math.min(1, lt / Math.max(0.5, d));

        if (isFlyShot) {
          // Smooth Around-The-World Camera Flyover: Room A (x=0) -> Earth (x=12) -> Room B (x=24)
          const p = smooth(progress);
          const arcWeight = Math.sin(p * Math.PI);
          const camX = p * 24;
          const camY = 1.75 + arcWeight * 4.4;
          const camZ = 4.55 + arcWeight * 1.4;
          cam.position.set(camX, camY, camZ);

          // Look seamlessly from Room A -> centered 3D Earth -> Room B
          const lookX = p * 24;
          const lookY = 1.42 + arcWeight * 2.78;
          const lookZ = -0.05 - arcWeight * 2.45;
          cam.lookAt(V3(lookX, lookY, lookZ));
        } else if (isLast) {
          cam.position.set(roomX, 1.74, 4.75 - progress * 0.18);
          cam.lookAt(V3(roomX, 1.38, 0.0));
        } else {
          const drift = Math.sin(progress * Math.PI) * 0.14;
          cam.position.set(roomX + drift, 1.72, 4.55 - progress * 0.16);
          cam.lookAt(V3(roomX, 1.40, -0.05));
        }

        E.render(scene, cam, { bloom: 0.20, aperture: 0.0005, focus: 3.8 });
        blit();
      }
    });
  });

  return { shots: S, cues: CUES };
}
