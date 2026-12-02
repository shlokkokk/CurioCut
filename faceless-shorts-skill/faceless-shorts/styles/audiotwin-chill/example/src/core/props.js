// AudioTwin Chill: Pinterest-Coded Warm Cozy Studio, 3D Earth Flyover & Frosted UI Props
import * as THREE from 'three';

/** Cozy Pinterest-Coded Room (variant: 'sunset' at x=0, or 'midnight' at x=24) */
export function cozyStudio(variant = 'sunset') {
  const g = new THREE.Group();
  const isMidnight = variant === 'midnight';

  // 1. Warm Wood Floor
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(18, 16),
    new THREE.MeshStandardMaterial({
      color: isMidnight ? '#231915' : '#3B281E',
      roughness: 0.45,
      metalness: 0.05
    })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.01;
  floor.receiveShadow = true;
  g.add(floor);

  // 2. Warm Pastel Dusk / Midnight Sky Backdrop behind Window
  const skyCanvas = document.createElement('canvas');
  skyCanvas.width = 512; skyCanvas.height = 512;
  const sctx = skyCanvas.getContext('2d');
  const grad = sctx.createLinearGradient(0, 0, 0, 512);
  if (isMidnight) {
    grad.addColorStop(0, '#0B1026');
    grad.addColorStop(0.6, '#1E1B4B');
    grad.addColorStop(1, '#312E81');
  } else {
    grad.addColorStop(0, '#2B1D38');
    grad.addColorStop(0.55, '#6D3B5E');
    grad.addColorStop(1, '#FDBA74');
  }
  sctx.fillStyle = grad;
  sctx.fillRect(0, 0, 512, 512);

  // Soft city bokeh lights in distance
  const bokehCols = isMidnight ? ['#FDE68A', '#38BDF8', '#1DB954'] : ['#FEF3C7', '#FDBA74', '#F9A8D4'];
  for (let i = 0; i < 45; i++) {
    sctx.fillStyle = bokehCols[i % bokehCols.length];
    sctx.globalAlpha = 0.25 + (i % 5) * 0.12;
    sctx.beginPath();
    sctx.arc((i * 73) % 512, 260 + ((i * 41) % 230), 3 + (i % 4) * 2.5, 0, Math.PI * 2);
    sctx.fill();
  }
  sctx.globalAlpha = 1;

  const skyTex = new THREE.CanvasTexture(skyCanvas);
  skyTex.colorSpace = THREE.SRGBColorSpace;
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(16, 11), new THREE.MeshBasicMaterial({ map: skyTex }));
  sky.position.set(0, 4.8, -4.6);
  g.add(sky);

  // 3. Cozy Window Frame
  const frameMat = new THREE.MeshStandardMaterial({ color: isMidnight ? '#1E293B' : '#4A3428', roughness: 0.6 });
  for (const x of [-4.5, 0, 4.5]) {
    const vBar = new THREE.Mesh(new THREE.BoxGeometry(0.12, 10, 0.14), frameMat);
    vBar.position.set(x, 4.8, -4.2);
    g.add(vBar);
  }
  const hBar = new THREE.Mesh(new THREE.BoxGeometry(14, 0.12, 0.14), frameMat);
  hBar.position.set(0, 0.9, -4.2);
  g.add(hBar);

  // 4. Warm Fairy String Lights across the Window
  const bulbMat = new THREE.MeshBasicMaterial({ color: '#FDE68A' });
  for (let i = -8; i <= 8; i++) {
    const bx = i * 0.55;
    const by = 3.55 - Math.cos(i * 0.28) * 0.42;
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 10), bulbMat);
    bulb.position.set(bx, by, -3.9);
    g.add(bulb);
  }

  // 5. Walnut / Oak Desk
  const deskMat = new THREE.MeshStandardMaterial({
    color: isMidnight ? '#3B2318' : '#5C3A28',
    roughness: 0.45,
    metalness: 0.05
  });
  const deskTop = new THREE.Mesh(new THREE.BoxGeometry(3.8, 0.08, 0.72), deskMat);
  deskTop.position.set(0, 0.74, 0.25);
  deskTop.receiveShadow = true;
  deskTop.castShadow = true;
  g.add(deskTop);

  // 6. Spinning Vinyl Turntable on Desk (Left)
  const ttGroup = new THREE.Group();
  ttGroup.position.set(-1.18, 0.80, 0.22);
  const ttBase = new THREE.Mesh(
    new THREE.BoxGeometry(0.56, 0.05, 0.44),
    new THREE.MeshStandardMaterial({ color: '#292524', roughness: 0.5 })
  );
  ttGroup.add(ttBase);
  const vinyl = new THREE.Mesh(
    new THREE.CylinderGeometry(0.18, 0.18, 0.012, 32),
    new THREE.MeshStandardMaterial({ color: '#09090B', roughness: 0.25, metalness: 0.3 })
  );
  vinyl.position.set(-0.04, 0.032, 0);
  ttGroup.add(vinyl);
  const label = new THREE.Mesh(
    new THREE.CylinderGeometry(0.06, 0.06, 0.014, 24),
    new THREE.MeshBasicMaterial({ color: '#1DB954' })
  );
  label.position.copy(vinyl.position);
  ttGroup.add(label);
  g.add(ttGroup);

  // 7. Cozy Warm Mushroom Desk Lamp (Right)
  const lampGroup = new THREE.Group();
  lampGroup.position.set(1.26, 0.78, 0.16);
  const lampStem = new THREE.Mesh(
    new THREE.CylinderGeometry(0.04, 0.06, 0.26, 16),
    new THREE.MeshStandardMaterial({ color: '#F5EFE6', roughness: 0.4 })
  );
  lampStem.position.y = 0.13;
  lampGroup.add(lampStem);
  const lampShade = new THREE.Mesh(
    new THREE.SphereGeometry(0.18, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.55),
    new THREE.MeshStandardMaterial({
      color: isMidnight ? '#FB923C' : '#FDE68A',
      emissive: '#F59E0B',
      emissiveIntensity: 0.55,
      roughness: 0.3
    })
  );
  lampShade.position.y = 0.24;
  lampGroup.add(lampShade);
  g.add(lampGroup);

  // 8. Potted Terracotta Plant on Desk Corner
  const pot = new THREE.Mesh(
    new THREE.CylinderGeometry(0.11, 0.08, 0.18, 16),
    new THREE.MeshStandardMaterial({ color: '#C2410C', roughness: 0.7 })
  );
  pot.position.set(-1.62, 0.87, 0.32);
  g.add(pot);
  const leafMat = new THREE.MeshStandardMaterial({ color: '#4D7C0F', roughness: 0.55 });
  for (let i = 0; i < 5; i++) {
    const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.09, 10, 10), leafMat);
    leaf.scale.set(1.2, 0.45, 0.9);
    const a = (i * Math.PI * 2) / 5;
    leaf.position.set(-1.62 + Math.cos(a) * 0.08, 1.02 + (i % 2) * 0.05, 0.32 + Math.sin(a) * 0.08);
    g.add(leaf);
  }

  // 9. Warm Ceramic Coffee / Matcha Mug
  const mug = new THREE.Mesh(
    new THREE.CylinderGeometry(0.06, 0.052, 0.11, 16),
    new THREE.MeshStandardMaterial({ color: '#FFFBEB', roughness: 0.3 })
  );
  mug.position.set(0.85, 0.84, 0.36);
  g.add(mug);

  // 10. Floating Warm Dust Motes
  const pCount = 36;
  const posArr = new Float32Array(pCount * 3);
  for (let i = 0; i < pCount * 3; i += 3) {
    posArr[i] = (Math.random() - 0.5) * 6;
    posArr[i + 1] = 0.9 + Math.random() * 2.8;
    posArr[i + 2] = (Math.random() - 0.5) * 3;
  }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute('position', new THREE.BufferAttribute(posArr, 3));
  g.add(new THREE.Points(pGeo, new THREE.PointsMaterial({ color: '#FDE68A', size: 0.032, transparent: true, opacity: 0.5 })));

  g.update = (t) => {
    vinyl.rotation.y = t * 1.8;
  };
  return g;
}

/** Around-The-World 3D Earth Transition Zone (x = 12, y = 4.2, z = -2.5) */
export function earthFlyoverZone() {
  const g = new THREE.Group();
  g.position.set(12, 4.2, -2.5);

  // Paint a gorgeous stylized Pinterest-coded Earth CanvasTexture (deep teal ocean + sage continents + clouds)
  const ec = document.createElement('canvas');
  ec.width = 1024; ec.height = 512;
  const ectx = ec.getContext('2d');

  const og = ectx.createLinearGradient(0, 0, 0, 512);
  og.addColorStop(0, '#0F4C81');
  og.addColorStop(0.5, '#1D70B8');
  og.addColorStop(1, '#0F4C81');
  ectx.fillStyle = og;
  ectx.fillRect(0, 0, 1024, 512);

  // Stylized warm sage/emerald continents
  const blobs = [
    [220, 175, 95, 58, 0.2], [290, 310, 62, 85, -0.3], // Americas
    [515, 165, 78, 48, 0.1], [540, 290, 68, 82, 0.15], // Europe / Africa
    [710, 175, 145, 72, -0.1], [815, 345, 58, 42, 0.2], // Asia / Australia
  ];
  for (const [bx, by, rx, ry, rot] of blobs) {
    ectx.fillStyle = '#34D399';
    ectx.beginPath();
    ectx.ellipse(bx, by, rx, ry, rot, 0, Math.PI * 2);
    ectx.fill();
    ectx.fillStyle = '#6EE7B7';
    ectx.beginPath();
    ectx.ellipse(bx - rx * 0.15, by - ry * 0.15, rx * 0.65, ry * 0.6, rot, 0, Math.PI * 2);
    ectx.fill();
  }

  // Soft drifting cloud wisps
  ectx.fillStyle = 'rgba(255, 251, 235, 0.35)';
  for (let i = 0; i < 18; i++) {
    ectx.beginPath();
    ectx.ellipse((i * 137) % 1024, 70 + ((i * 83) % 370), 55 + (i % 3) * 20, 14, 0, 0, Math.PI * 2);
    ectx.fill();
  }

  const earthTex = new THREE.CanvasTexture(ec);
  earthTex.colorSpace = THREE.SRGBColorSpace;

  const globe = new THREE.Mesh(
    new THREE.SphereGeometry(1.55, 48, 48),
    new THREE.MeshStandardMaterial({ map: earthTex, roughness: 0.45, metalness: 0.08 })
  );
  g.add(globe);

  // Soft warm atmospheric glow halo
  const halo = new THREE.Mesh(
    new THREE.SphereGeometry(1.66, 36, 36),
    new THREE.MeshBasicMaterial({ color: '#7DD3FC', transparent: true, opacity: 0.16, side: THREE.BackSide })
  );
  g.add(halo);

  // Glowing golden orbital flight arc connecting You -> Audio Twin
  const arc = new THREE.Mesh(
    new THREE.TorusGeometry(1.88, 0.032, 16, 72, Math.PI * 0.85),
    new THREE.MeshBasicMaterial({ color: '#FDE68A' })
  );
  arc.rotation.set(0.25, 0.0, 0.25);
  g.add(arc);

  // Two glowing City Pins on opposite sides
  const pinA = new THREE.Mesh(new THREE.SphereGeometry(0.10, 16, 16), new THREE.MeshBasicMaterial({ color: '#FDBA74' }));
  pinA.position.set(-1.25, 0.68, 0.72);
  const pinB = new THREE.Mesh(new THREE.SphereGeometry(0.10, 16, 16), new THREE.MeshBasicMaterial({ color: '#1DB954' }));
  pinB.position.set(1.25, 0.58, 0.75);
  g.add(pinA);
  g.add(pinB);

  // Traveling glowing signal pulse along the arc
  const pulse = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 16), new THREE.MeshBasicMaterial({ color: '#FFFFFF' }));
  g.add(pulse);

  g.update = (t) => {
    globe.rotation.y = t * 0.30;
    const ang = ((t * 0.9) % 1) * Math.PI * 0.85;
    pulse.position.set(Math.cos(ang + 0.25) * 1.88, Math.sin(ang + 0.25) * 1.88, 0.35);
  };
  return g;
}

/** Crisp Music / Soundwave Circle Badge (Spotify-inspired emerald icon) */
function drawMusicBadge(ctx, cx, cy, r) {
  ctx.save();
  ctx.fillStyle = '#1DB954';
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#091E16';
  ctx.lineCap = 'round';
  const arcs = [
    { dy: -r * 0.16, rad: r * 0.62, lw: r * 0.15, a0: -2.25, a1: -0.88 },
    { dy: r * 0.08, rad: r * 0.50, lw: r * 0.13, a0: -2.20, a1: -0.92 },
    { dy: r * 0.30, rad: r * 0.38, lw: r * 0.11, a0: -2.15, a1: -0.98 },
  ];
  for (const a of arcs) {
    ctx.lineWidth = a.lw;
    ctx.beginPath();
    ctx.arc(cx, cy + a.dy + a.rad * 0.45, a.rad, a.a0, a.a1);
    ctx.stroke();
  }
  ctx.restore();
}

/** Frosted Pinterest-Style 3D UI Cards */
export function createChillProp(line, scriptContext = {}, isLast = false) {
  const g = new THREE.Group();
  const propType = isLast ? 'comment_ui' : ((line && line.prop) || 'twin_card').toLowerCase();
  const ctaKw = (scriptContext.cta_keyword || 'TWIN').toUpperCase();

  if (propType === 'twin_globe') {
    // Globe shot uses the full 3D Earth flyover zone — no extra card needed
    return g;
  }

  const c = document.createElement('canvas');
  c.width = 640; c.height = 340;
  const ctx = c.getContext('2d');
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;

  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(0.96, 0.50),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, side: THREE.DoubleSide })
  );
  mesh.position.set(0, 0.88, 0.68);
  g.add(mesh);

  g.update = (t) => {
    ctx.clearRect(0, 0, 640, 340);

    // Warm frosted glass card
    const bg = ctx.createLinearGradient(0, 0, 640, 340);
    bg.addColorStop(0, 'rgba(28, 25, 23, 0.90)');
    bg.addColorStop(1, 'rgba(41, 30, 46, 0.90)');
    ctx.fillStyle = bg;
    ctx.roundRect(12, 12, 616, 316, 28);
    ctx.fill();

    ctx.strokeStyle = propType === 'comment_ui' ? '#1DB954' : '#FDE68A';
    ctx.lineWidth = 4;
    ctx.stroke();

    if (propType === 'comment_ui') {
      ctx.fillStyle = '#1DB954';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('SPOTIFY WRAPPED 2026 · AUDIOTWIN', 336, 68);
      drawMusicBadge(ctx, 76, 60, 22);

      ctx.fillStyle = '#FFFBEB';
      ctx.roundRect(110, 102, 420, 105, 24);
      ctx.fill();

      ctx.fillStyle = '#1C1917';
      ctx.font = '900 54px Inter, sans-serif';
      ctx.fillText(`Comment "${ctaKw}"`, 320, 174);

      ctx.fillStyle = '#FDE68A';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.fillText('Link sent straight to your DMs', 320, 268);
      ctx.textAlign = 'left';
    } else if (propType === 'match_meter') {
      ctx.fillStyle = '#FDE68A';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.fillText('5-CLUE TWIN MATCHER', 40, 64);
      drawMusicBadge(ctx, 572, 62, 24);

      ctx.fillStyle = '#1DB954';
      ctx.font = '900 72px Inter, sans-serif';
      ctx.fillText('98% MATCH', 40, 152);

      ctx.fillStyle = '#FFFBEB';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.fillText('✓ City   ✓ Age   ✓ Zodiac   ✓ Time   ✓ Join', 40, 224);

      ctx.fillStyle = '#D6D3D1';
      ctx.font = '22px Inter, sans-serif';
      ctx.fillText('600M listeners narrowed to 1 twin', 40, 276);
    } else if (propType === 'twin_lock') {
      ctx.fillStyle = '#1DB954';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.fillText('PRIVATE UNTIL MUTUAL ACCEPT', 40, 68);

      ctx.fillStyle = '#FFFBEB';
      ctx.font = '900 46px Inter, sans-serif';
      ctx.fillText('🔓 HANDLE UNLOCKED', 40, 154);

      ctx.fillStyle = '#FDE68A';
      ctx.font = 'bold 24px Inter, sans-serif';
      ctx.fillText('IG / Discord shared only when both accept', 40, 232);
    } else {
      ctx.fillStyle = '#1DB954';
      ctx.font = 'bold 22px Inter, sans-serif';
      ctx.fillText('SPOTIFY WRAPPED 2026 · AUDIO TWIN', 40, 60);
      drawMusicBadge(ctx, 572, 62, 26);

      ctx.fillStyle = '#FFFBEB';
      ctx.font = '900 42px Inter, sans-serif';
      ctx.fillText('SCORPIO · AGE 22', 40, 122);

      ctx.fillStyle = '#FDE68A';
      ctx.font = 'bold 26px Inter, sans-serif';
      ctx.fillText('📍 Near London   ·   🌙 Late Night', 40, 178);
      ctx.fillText('📅 Joined Spotify: July 2021', 40, 222);

      ctx.fillStyle = 'rgba(248, 113, 113, 0.20)';
      ctx.roundRect(40, 248, 536, 46, 12);
      ctx.fill();
      ctx.fillStyle = '#FCA5A5';
      ctx.font = 'bold 22px Inter, sans-serif';
      ctx.fillText('🔒 NO WAY TO MESSAGE THEM ON SPOTIFY', 58, 279);
    }

    tex.needsUpdate = true;
    mesh.position.y = 0.88 + Math.sin(t * 2.2) * 0.025;
  };

  return g;
}
