// Both passes use the same perspective camera, skinning, and travelling front.
// Projection compensates for the depth of each rest vertex to keep the native
// 3:2 artwork undistorted, even on tall screens.
const field = `
  uniform float time, hover, elapsed, intro, scalePx, featherTop;
  uniform vec2 pointer, tilt, pulse, frameSize;
  uniform vec4 weights;

  vec4 formation(vec2 uv) {
    // Bias the global interpolation by position. Work in four weights so a
    // selection can redirect a moving front without restarting or popping.
    float x = 6.2 * (uv.x - .51) + .55 * sin(5. * uv.y + 2. * uv.x);
    float y = 2.6 * (uv.y - .5);
    vec4 w = weights * exp2(vec4(x+y,-x+y,x-y,-x-y));
    return w / max(.00001, dot(w, vec4(1.)));
  }

  vec2 plane(vec2 uv) { return (uv - .5) * vec2(3., -2.); }
  float lens(float z) { return 1. - z * .2; }
  vec4 projectPoint(vec3 p) { return vec4(2. * p.xy / frameSize, -.2 * p.z, lens(p.z)); }

  float light(vec2 xy) {
    vec2 d = xy - pointer;
    return hover * exp(-10. * dot(d, d));
  }
  float ripple(vec2 xy) {
    float d = distance(xy, pulse) - elapsed * 1.4;
    return exp(-110. * d*d) * max(0., 1. - elapsed * .7);
  }

  vec3 rotateView(vec3 p) {
    vec2 a = tilt * vec2(.097, .068) + .011 * vec2(sin(time*.66), cos(time*.71));
    vec2 c = cos(a), s = sin(a);
    p.xz = mat2(c.x,-s.x,s.x,c.x) * p.xz;
    p.yz = mat2(c.y,-s.y,s.y,c.y) * p.yz;
    return p;
  }

  vec3 skin(vec3 target, int mode) {
    vec2 uv = target.xy;
    vec2 xy = plane(uv);
    float z = target.z;
    // Keep the eyes and nose near the form. On a tall canvas only the far
    // ends of the light trails extend off screen.
    float fit = mode == 0 ? frameSize.y * .5 : 1.;
    vec2 anchor = vec2(1.26,0.);
    float energy = light(anchor + fit * (xy - anchor));
    float t = time * .92;
    float edge = smoothstep(0.,.09,uv.y) * (1. - smoothstep(.9,1.,uv.y));
    if (mode == 0) {
      // The streaming filaments have a separate phase from the skull.
      float trail = 1. - smoothstep(.05,.51,uv.x);
      xy.y += trail * (.032 * sin(t * 1.8 + 12.*uv.x + 9.*uv.y) + .017 * sin(22.*uv.x - t));
      z += .09 * trail * sin(11.*uv.y - t);
      xy.y += .012 * sin(t * 1.4);
      vec2 iris = (uv - vec2(.736,.333)) * vec2(35.,27.);
      vec2 farEye = (uv - vec2(.895,.382)) * vec2(53.,39.);
      xy += tilt * .012 * (exp(-dot(iris,iris)) + .65 * exp(-dot(farEye,farEye)));
    } else if (mode == 1) {
      xy.y += .043 * sin(5.4 * uv.x + t) + .055 * energy * tilt.y;
      z += .12 * energy + .055 * sin(7. * uv.x + t);
      xy.x += .019 * sin(5. * uv.y + t);
    } else {
      float page = sin(9. * uv.x - 3. * uv.y);
      float turn = .046 * sin(t * 1.35 + 8. * uv.x) + .104 * energy;
      xy.y += .024 * sin(t) + turn * (1. - uv.y) * (1. + .4 * page);
      z += turn * page;
      xy.x += .023 * cos(t*.83 + page) * (1. - uv.y);
    }
    xy.y += .018 * ripple(xy);
    vec3 p = rotateView(vec3(xy * lens(z), z));
    // Anchor boundaries flush to the viewport, leaving the centre free.
    p.xy = mix(plane(uv) * lens(p.z), p.xy, edge * smoothstep(0.,.06,uv.x));
    p.xy = p.xy * fit + anchor * (1. - fit) * lens(p.z);
    return p;
  }

  vec3 spectrum(float u, float layer) {
    vec3 violet = vec3(.78,.17,1.);
    vec3 blue = vec3(.16,.36,1.);
    vec3 cyan = vec3(.08,.96,1.);
    return mix(mix(violet,blue,smoothstep(.13,.58,u)), cyan,
               smoothstep(.43,.77,u + .14 * sin(3.2 * layer + 4.*u)));
  }

  vec3 sound(float u, float row, float layer) {
    float x = 3. * (u - .5);
    float t = time * .78;
    float band = row - .5;
    float dx = x - pointer.x;
    float field = exp(-10. * dx*dx) * hover;
    float envelope = .035 + .76 * exp(-1.72 * x*x);
    float phase = (7.25 + 1.45 * layer) * x - t + 1.92 * layer + 1.72 * band + .58 * sin(3.*x + t);
    float crest = .67 * sin(phase) + .19 * sin(phase * 1.95 + t + band) + .07 * cos(13.*x - t);
    float y = (crest + .39 * band) * envelope * (1. - .16 * layer);
    y += (.14 - .14 * layer) * sin(2.85*x + t) + .035 * sin(4.*x - t);
    y += field * (.18 * crest + .12 * pointer.y + .044 * sin(14.*abs(dx) - 6.*t));
    y += .095 * ripple(vec2(x,y));
    y = y / (1. + .20 * y*y);
    float z = .49 - .46 * layer + band * .50 + .16 * cos(phase + 1.2);
    return rotateView(vec3(x * lens(z), y, z));
  }
`;

export const surfaceVertex =
  field +
  `
  uniform int mode;
  uniform float layer;
  varying vec2 coord;
  varying vec3 world;
  varying float presence;
  void main() {
    coord = position.xy;
    world = mode == 2 ? sound(coord.x,coord.y,layer) : skin(position,mode);
    vec2 uv = mode == 2 ? vec2(coord.x,.5-world.y*.5) : coord;
    presence = formation(uv)[mode];
    gl_Position = projectPoint(world);
  }
`;

export const surfaceFragment =
  field +
  `
  uniform sampler2D art;
  uniform int mode;
  uniform float layer;
  varying vec2 coord;
  varying vec3 world;
  varying float presence;
  void main() {
    vec2 xy = world.xy / lens(world.z);
    float hit = light(xy);
    float ping = ripple(xy);
    float edge = presence * (1. - presence) * 4.;
    vec3 color;
    if (mode == 2) {
      float band = coord.y * (30. - 4. * layer);
      float distanceToLine = abs(fract(band + .5) - .5);
      float width = max(fwidth(band),.002);
      float line = (1. - smoothstep(.025,.025 + width*.82,distanceToLine)) / (1. + width*1.2);
      float rim = exp(-44. * min(coord.y,1. - coord.y));
      float glint = pow(max(0.,cos(14.*coord.x - time*2.8 + layer)),8.);
      float peak = smoothstep(.06,.6,abs(xy.y));
      color = spectrum(coord.x,layer);
      color += vec3(.36,.34,.23) * (rim + .4 * peak);
      color *= (.018 + line * .7 + rim * .71) * (1. + .65 * peak + .55 * glint + hit);
      color *= (1. - .19 * layer) * smoothstep(0.,.13, min(coord.x,1.-coord.x));
    } else {
      vec2 st = coord;
      if (mode == 1) {
        // A small parallax shift confined to the landscape inside the front frame.
        float windowMask = smoothstep(.346,.39,st.x) * (1. - smoothstep(.76,.81,st.x)) *
          smoothstep(.30,.39,st.y) * (1. - smoothstep(.54,.61,st.y));
        st.x += windowMask * (.003 * sin(time*.68) - .005 * tilt.x);
      }
      color = texture2D(art,st).rgb;
      float energy = max(color.r,max(color.g,color.b));
      vec3 normal = normalize(cross(dFdx(world),dFdy(world)));
      float fresnel = pow(1. - abs(normal.z), 2.);
      vec3 ray = normalize(vec3(pointer - xy,.54));
      float shine = pow(max(dot(normal,normalize(ray + vec3(0.,0.,1.))),0.),14.);
      float flow = sin(st.x * 14. - time * 1.9 + 3. * st.y);
      color *= .99 + .05 * flow + .18 * hit;
      if (mode == 1) {
        float panel = floor(3. * st.x);
        float selected = 1. - step(.5,abs(panel - floor(pointer.x + 1.5)));
        color *= 1. + .14 * selected * hover;
        color += vec3(.24,.53,.72) * pow(max(0.,flow),12.) * energy * energy;
      }
      color += energy * vec3(.13,.53,.72) * (.24 * fresnel + .45 * hit * shine + .45 * ping);
      if(frameSize.x > 3.005) color *= smoothstep(0.,.14,st.x);
      color *= mix(1.,smoothstep(0.,.135,st.y),featherTop);
      color *= smoothstep(0.,.035,1. - st.x) * smoothstep(0.,.08,1. - st.y);
    }
    // The receding surface breaks into a bright moving seam of points.
    float strength = smoothstep(.025,.975,presence) * (1. - .44 * edge);
    gl_FragColor = vec4(color * strength * intro, 1.);
  }
`;

export const vertexShader =
  field +
  `
  attribute vec3 film, book, audio, positionTint, filmTint, bookTint;
  varying vec3 tint;
  void main() {
    float seed = fract(float(gl_VertexID) * .618034);
    float layer = floor(audio.y * 3.);
    vec2 uv = position.xy * weights.x + film.xy * weights.y +
              vec2(audio.x,.5) * weights.z + book.xy * weights.w;
    vec4 w = formation(uv + .053 * (seed - .5));
    float seam = 2. * (1. - dot(w,w));
    vec3 p = vec3(0.);
    if(w.x > .0001) p += w.x * skin(position,0);
    if(w.y > .0001) p += w.y * skin(film,1);
    if(w.z > .0001) p += w.z * sound(audio.x,fract(audio.y*3.),layer);
    if(w.w > .0001) p += w.w * skin(book,3);
    float phase = 6.283 * seed + .74 * time;
    p += vec3(.069 * sin(phase + p.y),.085 * cos(phase + p.x),.19 * sin(phase)) *
      (seam + .92 * (1. - intro));
    vec2 xy = p.xy / lens(p.z);
    vec2 delta = xy - pointer;
    float hit = light(xy);
    float ring = ripple(xy);
    p.xy += delta * hit * (.47 + .16 * sin(phase)) + .19 * ring * (xy - pulse);
    p.z += hit * .095 + ring * .12;
    float sparkle = pow(max(0.,sin(phase*2. + p.x*5.)),8.);
    vec3 dye = w.x * positionTint + w.y * filmTint + w.w * bookTint + w.z * spectrum(audio.x,layer);
    dye = mix(dye,vec3(.29,.86,1.),.22 * seam + .34 * hit);
    float bright = .15 + .31 * sparkle + .63 * hit + .6 * ring + .62 * seam + (1. - intro);
    float fade = smoothstep(0.,.05,min(uv.x,1. - uv.x)) * smoothstep(0.,.08,1. - uv.y);
    fade *= mix(1.,smoothstep(0.,.135,uv.y),featherTop);
    tint = dye * bright * fade * (.45 + .55 * seed);
    gl_Position = projectPoint(p);
    gl_PointSize = scalePx * (1.42 + 1.16 * seed + 1.2 * sparkle + 1.17 * seam + 1.1 * hit) / lens(p.z);
  }
`;

export const fragmentShader = `
  varying vec3 tint;
  void main() {
    vec2 d = gl_PointCoord - .5;
    float r = dot(d,d);
    gl_FragColor = vec4(tint * (exp(-24. * r) + .13 * exp(-9. * r)),1.);
  }
`;

export const letterVertex =
  field +
  `
  varying vec2 cell;
  varying float alpha;
  void main() {
    float id = float(gl_VertexID);
    vec2 xy = plane(position.xy);
    float t = .8 * time + id * 2.4;
    float hit = light(xy);
    xy.y += .068 * sin(t) + .14 * hit;
    xy.x += .023 * cos(t) + .08 * hit * (xy.x - pointer.x);
    float z = position.z + .18 * cos(t*.57);
    gl_Position = projectPoint(rotateView(vec3(xy * lens(z),z)));
    cell = vec2(mod(id,4.),floor(id/4.));
    alpha = (.63 + .21 * cos(t) + .4 * hit) * formation(position.xy).w;
    gl_PointSize = scalePx * (18. + 63. * z + 12. * hit);
  }
`;

export const letterFragment = `
  uniform sampler2D atlas;
  varying vec2 cell;
  varying float alpha;
  void main() {
    float glyph = texture2D(atlas,(cell + gl_PointCoord) / vec2(4.,2.)).a;
    gl_FragColor = vec4(vec3(.44,.86,1.) * glyph * alpha,1.);
  }
`;

// A small number of sprites add local scattering along the moving crests,
// instead of blurring the entire render into a full-screen bloom texture.
export const glowVertex = field + `
  varying vec3 tint;
  void main() {
    float id = float(gl_VertexID);
    float u = fract(id / 256.);
    float row = mod(floor(id/256.),2.);
    float layer = floor(id/512.);
    float random = fract(sin(id*51.04)*1823.54);
    vec3 p = sound(u,row,layer);
    float brightness = formation(vec2(u,.5 - p.y*.5)).z;
    float glint = .36 + .6 * pow(max(0.,cos(14.*u - time*2.8 + layer)),8.);
    float luminance = brightness * smoothstep(.0,.22,min(u,1.-u));
    bool dust = random < .39;
    if (dust) {
      p.xy += (.3 + .12 * sin(time + id)) * (random - .21) * vec2(sin(id),3.6 * cos(id));
      p.z += .28 * sin(id);
    }
    vec3 color = spectrum(u,layer);
    float hit = light(p.xy);
    tint = color * luminance * (glint + .62 * hit) * (dust ? 1.8 : .082);
    gl_PointSize = scalePx * (dust ? 1.8 + 4. * random : 36. + 28. * glint);
    gl_Position = projectPoint(p);
  }
`;
