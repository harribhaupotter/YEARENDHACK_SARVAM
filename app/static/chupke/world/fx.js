// Sound ripples, lamp glows, dust and floating symbols.
import * as THREE from 'three';
import * as tex from './textures.js';

// Colour, shape and size all differ, so the states read without colour vision.
export const SOUND = {
  whisper: { kind: 0, color: '#7fe3ff', every: 0.34, life: 1.1, size: 0.72, alpha: 1 },
  normal: { kind: 1, color: '#ffc14d', every: 0.26, life: 1.05, size: 1.45, alpha: 0.95 },
  shout: { kind: 2, color: '#ff5a3c', every: 0.17, life: 1.0, size: 3.1, alpha: 1 },
  unclear: { kind: 3, color: '#c9b8ee', every: 0.32, life: 1.0, size: 1.0, alpha: 0.85 },
  // Sounds that are not words.
  laugh: { kind: 4, color: '#ffe45e', every: 0.22, life: 0.9, size: 1.45, alpha: 0.95, hop: 0.3 }, // a string of bouncing beads
  cry: { kind: 5, color: '#5c9dff', every: 0.3, life: 1.35, size: 1.25, alpha: 1, hop: -0.45 }, // wavering, sinking
  sigh: { kind: 6, color: '#b8f2dc', every: 0.62, life: 1.9, size: 1.5, alpha: 0.75, hop: 0.12 }, // one soft slow breath
  cough: { kind: 7, color: '#e6dcc4', every: 0.19, life: 0.42, size: 1.15, alpha: 1 }, // short hard bursts
};

export class Ripples {
  constructor(scene, count = 28) {
    this.count = count; this.next = 0; this.wait = 0;
    const g = this.geo = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.instanceCount = count;
    const attr = (name, n) => { const a = new THREE.InstancedBufferAttribute(new Float32Array(count * n), n); a.setUsage(THREE.DynamicDrawUsage); g.setAttribute(name, a); return a; };
    this.center = attr('center', 3); this.info = attr('info', 4); this.tint = attr('tint', 3); // info: size, kind, alpha, flat
    this.items = Array.from({ length: count }, () => ({ age: 9, life: 1 }));
    this.mat = new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
      vertexShader: `attribute vec3 center; attribute vec4 info; attribute vec3 tint;
        varying vec2 p; varying vec4 i; varying vec3 c;
        void main(){ p=position.xy; i=info; c=tint;
          if(info.w>.5) gl_Position=projectionMatrix*viewMatrix*vec4(center+vec3(position.x,0.,position.y)*info.x,1.);
          else { vec4 v=viewMatrix*vec4(center,1.); v.xy+=position.xy*info.x; gl_Position=projectionMatrix*v; } }`,
      fragmentShader: `varying vec2 p; varying vec4 i; varying vec3 c;
        void main(){ float r=length(p), a=atan(p.y,p.x), k=i.y, edge=.86, w=.05, m=1.;
          if(k<.5){ w=.09; m=smoothstep(-.55,-.1,sin(a*9.)); }
          else if(k<1.5){ w=.045; }
          else if(k<2.5){ float s=abs(fract(a*14./6.28318)-.5)*2.; edge=.68+.24*s; w=.055; }
          else if(k<3.5){ edge=.78+.1*sin(a*5.); w=.05; m=step(.0,sin(a*4.)); }
          else if(k<4.5){ w=.085; m=smoothstep(.25,.75,cos(a*13.+i.x*5.)); edge=.86; }
          else if(k<5.5){ edge=.8+.07*sin(a*7.+r*4.); w=.05; }
          else if(k<6.5){ edge=.74; w=.24; }
          else { edge=.62+.3*fract(a*9./6.28318+.13*sin(a*3.)); w=.1; m=step(.35,fract(a*9./6.28318)); }
          float ring=smoothstep(w,w*.35,abs(r-edge))*m, rim=smoothstep(w*2.2,w*.6,abs(r-edge))*m;
          float fill=k>1.5&&k<2.5 ? .16*smoothstep(1.,.2,r)*step(r,edge) : .07*step(r,edge);
          if(i.w>.5){ ring*=.75; fill*=1.5; }
          float al=max(ring,max(rim*.45,fill));
          gl_FragColor=vec4(mix(vec3(.02,.02,.09),c,clamp((ring+fill*4.)/max(al,.001),0.,1.)),al*i.z);
          #include <colorspace_fragment>
        }`,
    });
    this.mesh = new THREE.Mesh(g, this.mat);
    this.mesh.frustumCulled = false; this.mesh.renderOrder = 20;
    scene.add(this.mesh);
  }

  emit(state, level, mouth, dt) {
    const s = SOUND[state];
    if (!s) { this.wait = 0; return; }
    this.wait -= dt;
    if (this.wait > 0) return;
    this.wait = s.every;
    const size = s.size * (0.8 + 0.4 * Math.min(1, Math.max(0, level ?? 0.5)));
    for (const flat of [0, 1]) {
      const i = this.next; this.next = (i + 1) % this.count;
      this.items[i] = { age: 0, life: s.life, size: flat ? size * 1.15 : size, alpha: s.alpha, y: mouth.y, hop: flat ? 0 : s.hop || 0 };
      this.center.setXYZ(i, mouth.x, flat ? 0.03 : mouth.y, mouth.z);
      new THREE.Color(s.color).toArray(this.tint.array, i * 3);
      this.info.setXYZW(i, 0, s.kind, 0, flat);
    }
    this.center.needsUpdate = this.tint.needsUpdate = true;
  }

  update(dt) {
    this.items.forEach((o, i) => {
      o.age += dt;
      const u = Math.min(1, o.age / o.life), grow = 1 - (1 - u) ** 2;
      if (o.hop && u < 1) { this.center.setY(i, o.y + o.hop * (o.hop > 0 ? grow : u * u)); this.center.needsUpdate = true; }
      this.info.setX(i, u < 1 ? o.size * (0.12 + 0.88 * grow) : 0);
      this.info.setZ(i, u < 1 ? o.alpha * (1 - u) ** 0.9 : 0);
    });
    this.info.needsUpdate = true;
  }

  clear() { this.items.forEach((o) => { o.age = 9; }); this.wait = 0; }
  dispose() { this.geo.dispose(); this.mat.dispose(); }
}

const POINT_VERT = `attribute float size; attribute vec3 tint; attribute float phase; uniform float time; uniform float scale; uniform float calm; uniform float dim; varying vec3 c; varying float f;
  void main(){ vec3 q=position; f=1.;
  #ifdef DUST
    q.x+=sin(time*.13+phase)*.7; q.y+=mod(time*.05+phase,3.4)-1.2; q.z+=cos(time*.1+phase*2.)*.5; f=.35+.65*sin(time*.6+phase*3.)*sin(time*.6+phase*3.);
  #else
    f=1.-calm*.16*(sin(time*9.+phase)*.5+sin(time*17.3+phase*2.1)*.5);
  #endif
    c=tint*dim; vec4 v=modelViewMatrix*vec4(q,1.); gl_Position=projectionMatrix*v; gl_PointSize=size*scale*f/-v.z; }`;

/** One draw call for any number of soft additive dots. */
export class Dots {
  constructor(scene, list, { dust = false, calm = 1 } = {}) {
    this.geo = new THREE.BufferGeometry();
    const flat = (k) => new THREE.Float32BufferAttribute(list.flatMap(k), 1);
    this.geo.setAttribute('position', new THREE.Float32BufferAttribute(list.flatMap((d) => d.at), 3));
    this.geo.setAttribute('tint', new THREE.Float32BufferAttribute(list.flatMap((d) => new THREE.Color(d.color).multiplyScalar(d.power ?? 1).toArray()), 3));
    this.geo.setAttribute('size', flat((d) => d.size)); this.geo.setAttribute('phase', flat((d) => d.phase ?? Math.random() * 40));
    this.map = tex.radial([[0, 'rgba(255,255,255,1)'], [0.12, 'rgba(255,255,255,.62)'], [0.4, 'rgba(255,255,255,.14)'], [1, 'rgba(255,255,255,0)']]);
    this.mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, defines: dust ? { DUST: 1 } : {},
      uniforms: { time: { value: 0 }, scale: { value: 1 }, calm: { value: calm }, dim: { value: 1 }, map: { value: this.map } },
      vertexShader: POINT_VERT,
      fragmentShader: `uniform sampler2D map; varying vec3 c; varying float f; void main(){ gl_FragColor=vec4(c*f,texture2D(map,gl_PointCoord).a);
        #include <colorspace_fragment>
      }`,
    });
    this.points = new THREE.Points(this.geo, this.mat);
    this.points.frustumCulled = false; this.points.renderOrder = 5;
    scene.add(this.points);
  }
  /** 1 is full light; below that the lamps gutter. */
  set dim(v) { this.mat.uniforms.dim.value = v; }
  update(time, scale) { this.mat.uniforms.time.value = time; this.mat.uniforms.scale.value = scale; }
  dispose() { this.geo.dispose(); this.mat.dispose(); this.map.dispose(); }
}

/** Zzz, ? and ! above a guard's head. */
export class Mood {
  constructor(scene, maps) {
    this.scene = scene; this.time = Math.random() * 3; this.pop = 0; this.kind = null;
    const make = (map, order = 21) => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthTest: false, fog: false })); s.renderOrder = order; s.visible = false; scene.add(s); return s; };
    this.z = [0, 1, 2].map(() => make(maps.z)); this.ask = make(maps.ask); this.bang = make(maps.bang);
  }
  set(kind) { if (kind !== this.kind) { this.kind = kind; this.pop = 0; } }
  update(dt, head, still) {
    this.time += dt; this.pop += dt;
    this.z.forEach((s, i) => {
      s.visible = this.kind === 'z';
      const u = still ? 0.25 + i * 0.25 : (this.time * 0.42 + i / 3) % 1;
      s.position.set(head.x + 0.2 + u * 0.4 + Math.sin(u * 7) * 0.05, head.y + 0.28 + u * 0.75, head.z + 0.1);
      s.scale.setScalar(0.13 + u * 0.24); s.material.opacity = Math.sin(Math.min(1, u * 1.05) * Math.PI) ** 0.7;
    });
    for (const [name, s] of [['ask', this.ask], ['bang', this.bang]]) {
      s.visible = this.kind === name;
      const p = Math.min(1, this.pop / 0.28), size = (name === 'bang' ? 0.72 : 0.5) * (still ? 1 : 1 + 0.6 * Math.sin(p * Math.PI)) * p;
      s.position.set(head.x, head.y + 0.62 + (still ? 0 : Math.sin(this.time * 6) * 0.025), head.z); s.scale.setScalar(Math.max(0.001, size));
    }
  }
  dispose() { for (const s of [...this.z, this.ask, this.bang]) { this.scene.remove(s); s.material.dispose(); } }
}

const NOISE = `float h(vec2 p){ return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5); }
  float n(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y); }
  float cloud(vec2 p){ return n(p)*.55+n(p*2.1+7.)*.3+n(p*4.3+3.)*.15; }`;

/** Thin mist lying on the floor, and one pale shape that shows itself for a moment. */
export class Mist {
  constructor(scene, x, wide) {
    this.time = { value: 0 }; this.show = { value: 0 }; this.scene = scene; this.group = new THREE.Group(); scene.add(this.group);
    const pos = [], uv = [], idx = [];
    [[-1.9, 0.75], [-1.1, 0.6], [-0.3, 0.6], [0.5, 0.55], [1.3, 0.6]].forEach(([z, high], i) => {
      for (const [a, b] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { pos.push(x + a * wide / 2, b * high, z - b * 0.1); uv.push((a * wide) / 2 + i * 13.7, b); }
      idx.push(...[0, 1, 2, 0, 2, 3].map((k) => k + i * 4));
    });
    const make = (p, u, ix, frag) => {
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); g.setIndex(ix);
      const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { time: this.time, show: this.show }, vertexShader: 'varying vec2 u; void main(){ u=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: `uniform float time; uniform float show; varying vec2 u; ${NOISE} ${frag}` }));
      m.frustumCulled = false; m.renderOrder = 3; this.group.add(m); return m;
    };
    make(pos, uv, idx, `void main(){ float c=cloud(vec2(u.x*.7+time*.11,u.y*1.3-time*.05)); float a=smoothstep(.32,.85,c+.22*(1.-u.y))*smoothstep(1.,.25,u.y)*smoothstep(0.,.12,u.y); gl_FragColor=vec4(.42,.6,.86,a*.34);
      #include <colorspace_fragment>
    }`);
    this.veil = make([-0.55, 0, 0, 0.55, 0, 0, 0.55, 1.9, 0, -0.55, 1.9, 0], [-1, 0, 1, 0, 1, 1, -1, 1], [0, 1, 2, 0, 2, 3], `void main(){ vec2 p=u; p.x+=(cloud(vec2(u.y*2.,time*.7))-.5)*.5*(1.2-u.y);
      float w=mix(.8,.34,smoothstep(.1,.72,u.y)), body=smoothstep(w,w*.45,abs(p.x))*smoothstep(0.,.35,u.y)*(1.-smoothstep(.8,.84,u.y+p.x*p.x*1.2));
      float eye=smoothstep(.1,.05,length((vec2(abs(p.x)-.13,(u.y-.68)*2.2))*vec2(1.,.8)))+smoothstep(.13,.06,length(vec2(p.x,(u.y-.56)*1.6)));
      float a=body*(.45+.6*cloud(vec2(p.x*3.,u.y*2.6-time*.6)))*(1.-min(1.,eye)*.85)*show; gl_FragColor=vec4(.66,.86,1.,a*.75);
      #include <colorspace_fragment>
    }`);
    this.veil.visible = false;
  }
  place(x, y, z) { this.veil.position.set(x, y, z); }
  update(time, show) { this.time.value = time; this.show.value = show; this.veil.visible = show > 0.01; }
  dispose() { this.scene.remove(this.group); this.group.children.forEach((m) => { m.geometry.dispose(); m.material.dispose(); }); }
}
