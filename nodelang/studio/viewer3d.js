"use strict";

/**
 * Offline WebGL 3D Viewer for NodeLang Studio (inspired by 3dviewer.net).
 * Zero external dependencies — pure WebGL 1.0 + minimal matrix math.
 */

class NodeViewer3D {
  constructor(canvas) {
    this.canvas = canvas;
    this.gl = canvas.getContext("webgl", { antialias: true, alpha: false });
    if (!this.gl) {
      throw new Error("WebGL is not supported in this browser.");
    }

    this.parts = [];
    this.textures = {};
    this.selectedPart = -1;
    this.showGrid = true;
    this.showAxes = true;
    this.showWireframe = false;
    this.autoRotate = false;
    this.darkBg = true;
    this._fallbackTex = null;

    // Orbit camera state (right-handed Y-up)
    this.yaw = 0.78;
    this.pitch = 0.45;
    this.distance = 10;
    this.target = [0, 1.5, 0];
    this.fov = (45 * Math.PI) / 180;

    this._initShaders();
    this._initHelpers();
    this._bindControls();
    this.resize();
    window.addEventListener("resize", () => this.resize());
    if (typeof ResizeObserver !== "undefined" && this.canvas.parentElement) {
      this._resizeObserver = new ResizeObserver(() => this.resize());
      this._resizeObserver.observe(this.canvas.parentElement);
    }

    this._lastTime = performance.now();
    this._loop = (now) => {
      const dt = Math.min(0.05, (now - this._lastTime) / 1000);
      this._lastTime = now;
      if (this.autoRotate) {
        this.yaw += dt * 0.6;
      }
      this.render();
      requestAnimationFrame(this._loop);
    };
    requestAnimationFrame(this._loop);
  }

  _compile(type, src) {
    const gl = this.gl;
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(sh) || "Shader compile failed");
    }
    return sh;
  }

  _link(vs, fs) {
    const gl = this.gl;
    const prog = gl.createProgram();
    gl.attachShader(prog, this._compile(gl.VERTEX_SHADER, vs));
    gl.attachShader(prog, this._compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(prog) || "Program link failed");
    }
    return prog;
  }

  _initShaders() {
    this.meshProg = this._link(
      `
      attribute vec3 aPos;
      attribute vec3 aNorm;
      attribute vec2 aUV;
      uniform mat4 uMVP;
      varying vec3 vNorm;
      varying vec2 vUV;
      void main() {
        vNorm = aNorm;
        vUV = aUV;
        gl_Position = uMVP * vec4(aPos, 1.0);
      }
      `,
      `
      precision mediump float;
      varying vec3 vNorm;
      varying vec2 vUV;
      uniform vec3 uColor;
      uniform float uHighlight;
      uniform sampler2D uTex;
      uniform float uHasTex;
      void main() {
        vec3 n = normalize(vNorm);
        vec3 key = normalize(vec3(0.55, 0.85, 0.65));
        vec3 fill = normalize(vec3(-0.7, 0.25, -0.4));
        vec3 rim = normalize(vec3(0.1, 0.4, -0.9));
        float dKey = max(dot(n, key), 0.0);
        float dFill = max(dot(n, fill), 0.0);
        float dRim = max(dot(n, rim), 0.0);
        float hemi = 0.28 + 0.16 * n.y;
        float light = hemi + dKey * 0.68 + dFill * 0.22 + dRim * 0.18;
        vec3 base = uHasTex > 0.5 ? texture2D(uTex, vUV).rgb * uColor : uColor;
        vec3 col = base * light;
        col = mix(col, vec3(0.35, 0.85, 1.0), uHighlight * 0.35);
        gl_FragColor = vec4(col, 1.0);
      }
      `
    );

    // 1x1 white fallback texture for non-textured parts
    const gl = this.gl;
    this._fallbackTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this._fallbackTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));

    this.lineProg = this._link(
      `
      attribute vec3 aPos;
      attribute vec3 aCol;
      uniform mat4 uMVP;
      varying vec3 vCol;
      void main() {
        vCol = aCol;
        gl_Position = uMVP * vec4(aPos, 1.0);
      }
      `,
      `
      precision mediump float;
      varying vec3 vCol;
      void main() {
        gl_FragColor = vec4(vCol, 1.0);
      }
      `
    );
  }

  _initHelpers() {
    const gl = this.gl;

    // Ground grid on XZ (y = 0)
    const gPos = [];
    const gCol = [];
    const half = 20;
    for (let i = -half; i <= half; i += 1) {
      const major = i % 5 === 0;
      const c = i === 0 ? [0.38, 0.46, 0.58] : major ? [0.24, 0.30, 0.40] : [0.16, 0.21, 0.29];
      gPos.push(-half, 0, i, half, 0, i);
      gCol.push(...c, ...c);
      gPos.push(i, 0, -half, i, 0, half);
      gCol.push(...c, ...c);
    }
    this.gridBuf = {
      pos: this._createBuf(new Float32Array(gPos)),
      col: this._createBuf(new Float32Array(gCol)),
      count: gPos.length / 3,
    };

    // RGB XYZ axes
    const aPos = [0, 0.005, 0, 5, 0.005, 0, 0, 0.005, 0, 0, 5, 0, 0, 0.005, 0, 0, 0.005, 5];
    const aCol = [1, 0.3, 0.3, 1, 0.3, 0.3, 0.3, 1, 0.4, 0.3, 1, 0.4, 0.35, 0.65, 1, 0.35, 0.65, 1];
    this.axesBuf = {
      pos: this._createBuf(new Float32Array(aPos)),
      col: this._createBuf(new Float32Array(aCol)),
      count: 6,
    };
  }

  _createBuf(data, target = this.gl.ARRAY_BUFFER) {
    const gl = this.gl;
    const b = gl.createBuffer();
    gl.bindBuffer(target, b);
    gl.bufferData(target, data, gl.STATIC_DRAW);
    return b;
  }

  _bindControls() {
    let dragging = false;
    let panMode = false;
    let lastX = 0;
    let lastY = 0;

    this.canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    this.canvas.addEventListener("mousedown", (e) => {
      dragging = true;
      panMode = e.button === 2 || e.button === 1 || e.shiftKey;
      lastX = e.clientX;
      lastY = e.clientY;
    });
    window.addEventListener("mouseup", () => {
      dragging = false;
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      if (panMode) {
        const scale = this.distance * 0.0018;
        const right = [Math.cos(this.yaw), 0, -Math.sin(this.yaw)];
        const up = [0, 1, 0];
        this.target[0] -= right[0] * dx * scale;
        this.target[2] -= right[2] * dx * scale;
        this.target[1] += up[1] * dy * scale;
      } else {
        this.yaw -= dx * 0.008;
        this.pitch = Math.max(-1.48, Math.min(1.48, this.pitch + dy * 0.008));
      }
    });
    this.canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        const factor = e.deltaY > 0 ? 1.12 : 0.89;
        this.distance = Math.max(0.5, Math.min(250, this.distance * factor));
      },
      { passive: false }
    );

    // Touch controls: 1-finger orbit, 2-finger pinch zoom + pan
    let touchState = null;
    const touchDist = (t0, t1) => Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY);
    const touchMid = (t0, t1) => [(t0.clientX + t1.clientX) * 0.5, (t0.clientY + t1.clientY) * 0.5];

    this.canvas.addEventListener(
      "touchstart",
      (e) => {
        if (e.touches.length === 1) {
          touchState = { mode: "orbit", x: e.touches[0].clientX, y: e.touches[0].clientY };
        } else if (e.touches.length >= 2) {
          const [mx, my] = touchMid(e.touches[0], e.touches[1]);
          touchState = {
            mode: "pinch",
            dist: Math.max(1, touchDist(e.touches[0], e.touches[1])),
            mx,
            my,
          };
        }
        e.preventDefault();
      },
      { passive: false }
    );

    this.canvas.addEventListener(
      "touchmove",
      (e) => {
        if (!touchState) return;
        e.preventDefault();
        if (e.touches.length === 1 && touchState.mode === "orbit") {
          const dx = e.touches[0].clientX - touchState.x;
          const dy = e.touches[0].clientY - touchState.y;
          touchState.x = e.touches[0].clientX;
          touchState.y = e.touches[0].clientY;
          this.yaw -= dx * 0.01;
          this.pitch = Math.max(-1.48, Math.min(1.48, this.pitch + dy * 0.01));
        } else if (e.touches.length >= 2) {
          const d = Math.max(1, touchDist(e.touches[0], e.touches[1]));
          const [mx, my] = touchMid(e.touches[0], e.touches[1]);
          if (touchState.mode !== "pinch") {
            touchState = { mode: "pinch", dist: d, mx, my };
            return;
          }
          const ratio = touchState.dist / d;
          this.distance = Math.max(0.5, Math.min(250, this.distance * ratio));
          const dx = mx - touchState.mx;
          const dy = my - touchState.my;
          const scale = this.distance * 0.002;
          const right = [Math.cos(this.yaw), 0, -Math.sin(this.yaw)];
          this.target[0] -= right[0] * dx * scale;
          this.target[2] -= right[2] * dx * scale;
          this.target[1] += dy * scale;
          touchState.dist = d;
          touchState.mx = mx;
          touchState.my = my;
        }
      },
      { passive: false }
    );

    const endTouch = () => {
      touchState = null;
    };
    this.canvas.addEventListener("touchend", endTouch);
    this.canvas.addEventListener("touchcancel", endTouch);
  }

  resize() {
    const parent = this.canvas.parentElement;
    if (!parent) return;
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.floor(parent.clientWidth * dpr));
    const h = Math.max(1, Math.floor(parent.clientHeight * dpr));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    this.gl.viewport(0, 0, this.canvas.width, this.canvas.height);
  }

  _nearestPow2(n) {
    let p = 1;
    while (p < n && p < 512) p <<= 1;
    return Math.min(512, p);
  }

  _loadTexture(dataUri) {
    const gl = this.gl;
    const tex = gl.createTexture();
    const state = { glTex: tex, ready: false };
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([200, 200, 200, 255]));

    const img = new Image();
    img.onload = () => {
      // Draw onto power-of-two canvas so WebGL 1.0 REPEAT + mipmaps work for any image size
      const w = this._nearestPow2(img.width || 64);
      const h = this._nearestPow2(img.height || 64);
      const off = document.createElement("canvas");
      off.width = w;
      off.height = h;
      const ctx = off.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);

      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, off);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.generateMipmap(gl.TEXTURE_2D);
      state.ready = true;
    };
    img.src = dataUri;
    return state;
  }

  setMesh(meshJson, autoFit = false) {
    const gl = this.gl;
    // Free previous GPU buffers & textures
    for (const p of this.parts) {
      gl.deleteBuffer(p.posBuf);
      gl.deleteBuffer(p.normBuf);
      gl.deleteBuffer(p.uvBuf);
      gl.deleteBuffer(p.wireBuf);
      gl.deleteBuffer(p.wireColBuf);
    }
    for (const t of Object.values(this.textures)) {
      gl.deleteTexture(t.glTex);
    }
    this.parts = [];
    this.textures = {};
    this.selectedPart = -1;

    if (!meshJson || !meshJson.parts) return;
    this.bounds = meshJson.stats ? meshJson.stats.bounds : null;

    if (meshJson.textures) {
      for (const [tid, uri] of Object.entries(meshJson.textures)) {
        this.textures[tid] = this._loadTexture(uri);
      }
    }

    for (const raw of meshJson.parts) {
      const verts = new Float32Array(raw.vertices);
      const norms = new Float32Array(raw.normals);
      const vertCount = verts.length / 3;
      const uvs = raw.uvs && raw.uvs.length === vertCount * 2
        ? new Float32Array(raw.uvs)
        : new Float32Array(vertCount * 2);
      const wireVerts = [];
      for (let i = 0; i < raw.indices.length; i += 3) {
        const a = raw.indices[i] * 3;
        const b = raw.indices[i + 1] * 3;
        const c = raw.indices[i + 2] * 3;
        wireVerts.push(
          verts[a], verts[a + 1], verts[a + 2], verts[b], verts[b + 1], verts[b + 2],
          verts[b], verts[b + 1], verts[b + 2], verts[c], verts[c + 1], verts[c + 2],
          verts[c], verts[c + 1], verts[c + 2], verts[a], verts[a + 1], verts[a + 2]
        );
      }
      const wCols = new Float32Array((wireVerts.length / 3) * 3);
      for (let i = 0; i < wCols.length; i += 3) {
        wCols[i] = 0.08;
        wCols[i + 1] = 0.12;
        wCols[i + 2] = 0.18;
      }

      this.parts.push({
        name: raw.name,
        color: raw.color || [0.78, 0.82, 0.88],
        materialId: raw.materialId || null,
        visible: true,
        vertCount,
        posBuf: this._createBuf(verts),
        normBuf: this._createBuf(norms),
        uvBuf: this._createBuf(uvs),
        wireBuf: this._createBuf(new Float32Array(wireVerts)),
        wireColBuf: this._createBuf(wCols),
        wireCount: wireVerts.length / 3,
      });
    }

    if (autoFit) {
      this.fitCamera();
    }
  }

  fitCamera() {
    if (!this.bounds) {
      this.target = [0, 1, 0];
      this.distance = 10;
      return;
    }
    const mn = this.bounds.min;
    const mx = this.bounds.max;
    this.target = [(mn[0] + mx[0]) * 0.5, (mn[1] + mx[1]) * 0.5, (mn[2] + mx[2]) * 0.5];
    const dx = mx[0] - mn[0];
    const dy = mx[1] - mn[1];
    const dz = mx[2] - mn[2];
    const radius = Math.max(0.5, Math.hypot(dx, dy, dz) * 0.5);
    this.distance = radius / Math.sin(this.fov * 0.5) * 1.45;
  }

  setPreset(preset) {
    if (preset === "iso") {
      this.yaw = 0.78;
      this.pitch = 0.45;
      this.fitCamera();
    } else if (preset === "front") {
      this.yaw = 0.0;
      this.pitch = 0.0;
      this.fitCamera();
    } else if (preset === "top") {
      this.yaw = 0.0;
      this.pitch = 1.47;
      this.fitCamera();
    } else if (preset === "right") {
      this.yaw = Math.PI / 2;
      this.pitch = 0.0;
      this.fitCamera();
    } else if (preset === "fit") {
      this.fitCamera();
    }
  }

  _perspective(fov, aspect, near, far) {
    const f = 1.0 / Math.tan(fov / 2);
    const nf = 1 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0,
    ]);
  }

  _lookAt(eye, center, up) {
    let zx = eye[0] - center[0], zy = eye[1] - center[1], zz = eye[2] - center[2];
    let zl = Math.hypot(zx, zy, zz) || 1;
    zx /= zl; zy /= zl; zz /= zl;
    let xx = up[1] * zz - up[2] * zy;
    let xy = up[2] * zx - up[0] * zz;
    let xz = up[0] * zy - up[1] * zx;
    let xl = Math.hypot(xx, xy, xz) || 1;
    xx /= xl; xy /= xl; xz /= xl;
    const yx = zy * xz - zz * xy;
    const yy = zz * xx - zx * xz;
    const yz = zx * xy - zy * xx;
    return new Float32Array([
      xx, yx, zx, 0,
      xy, yy, zy, 0,
      xz, yz, zz, 0,
      -(xx * eye[0] + xy * eye[1] + xz * eye[2]),
      -(yx * eye[0] + yy * eye[1] + yz * eye[2]),
      -(zx * eye[0] + zy * eye[1] + zz * eye[2]),
      1,
    ]);
  }

  _mul(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c += 1) {
      for (let r = 0; r < 4; r += 1) {
        out[c * 4 + r] =
          a[r] * b[c * 4] +
          a[4 + r] * b[c * 4 + 1] +
          a[8 + r] * b[c * 4 + 2] +
          a[12 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  render() {
    const gl = this.gl;
    this.resize();
    if (this.darkBg) {
      gl.clearColor(0.067, 0.094, 0.133, 1.0);
    } else {
      gl.clearColor(0.92, 0.94, 0.97, 1.0);
    }
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);

    const aspect = this.canvas.width / Math.max(1, this.canvas.height);
    const proj = this._perspective(this.fov, aspect, 0.05, 800);
    const ex = this.target[0] + this.distance * Math.cos(this.pitch) * Math.sin(this.yaw);
    const ey = this.target[1] + this.distance * Math.sin(this.pitch);
    const ez = this.target[2] + this.distance * Math.cos(this.pitch) * Math.cos(this.yaw);
    const view = this._lookAt([ex, ey, ez], this.target, [0, 1, 0]);
    const mvp = this._mul(proj, view);

    // Draw grid & axes
    gl.useProgram(this.lineProg);
    const lMvp = gl.getUniformLocation(this.lineProg, "uMVP");
    const lPos = gl.getAttribLocation(this.lineProg, "aPos");
    const lCol = gl.getAttribLocation(this.lineProg, "aCol");
    gl.uniformMatrix4fv(lMvp, false, mvp);
    gl.enableVertexAttribArray(lPos);
    gl.enableVertexAttribArray(lCol);

    if (this.showGrid) {
      gl.bindBuffer(gl.ARRAY_BUFFER, this.gridBuf.pos);
      gl.vertexAttribPointer(lPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.gridBuf.col);
      gl.vertexAttribPointer(lCol, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.LINES, 0, this.gridBuf.count);
    }

    if (this.showAxes) {
      gl.bindBuffer(gl.ARRAY_BUFFER, this.axesBuf.pos);
      gl.vertexAttribPointer(lPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.axesBuf.col);
      gl.vertexAttribPointer(lCol, 3, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.LINES, 0, this.axesBuf.count);
    }

    // Draw shaded mesh parts
    gl.useProgram(this.meshProg);
    const mMvp = gl.getUniformLocation(this.meshProg, "uMVP");
    const mColor = gl.getUniformLocation(this.meshProg, "uColor");
    const mHigh = gl.getUniformLocation(this.meshProg, "uHighlight");
    const mTex = gl.getUniformLocation(this.meshProg, "uTex");
    const mHasTex = gl.getUniformLocation(this.meshProg, "uHasTex");
    const mPos = gl.getAttribLocation(this.meshProg, "aPos");
    const mNorm = gl.getAttribLocation(this.meshProg, "aNorm");
    const mUV = gl.getAttribLocation(this.meshProg, "aUV");
    gl.uniformMatrix4fv(mMvp, false, mvp);
    gl.uniform1i(mTex, 0);
    gl.enableVertexAttribArray(mPos);
    gl.enableVertexAttribArray(mNorm);
    gl.enableVertexAttribArray(mUV);

    for (let i = 0; i < this.parts.length; i += 1) {
      const p = this.parts[i];
      if (!p.visible || p.vertCount === 0) continue;
      gl.bindBuffer(gl.ARRAY_BUFFER, p.posBuf);
      gl.vertexAttribPointer(mPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, p.normBuf);
      gl.vertexAttribPointer(mNorm, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, p.uvBuf);
      gl.vertexAttribPointer(mUV, 2, gl.FLOAT, false, 0, 0);

      const texEntry = p.materialId ? this.textures[p.materialId] : null;
      gl.activeTexture(gl.TEXTURE0);
      if (texEntry && texEntry.ready) {
        gl.bindTexture(gl.TEXTURE_2D, texEntry.glTex);
        gl.uniform1f(mHasTex, 1.0);
      } else {
        gl.bindTexture(gl.TEXTURE_2D, this._fallbackTex);
        gl.uniform1f(mHasTex, 0.0);
      }

      gl.uniform3fv(mColor, p.color);
      gl.uniform1f(mHigh, i === this.selectedPart ? 1.0 : 0.0);
      gl.drawArrays(gl.TRIANGLES, 0, p.vertCount);
    }

    if (this.showWireframe) {
      gl.useProgram(this.lineProg);
      gl.uniformMatrix4fv(lMvp, false, mvp);
      for (const p of this.parts) {
        if (!p.visible || p.wireCount === 0) continue;
        gl.bindBuffer(gl.ARRAY_BUFFER, p.wireBuf);
        gl.vertexAttribPointer(lPos, 3, gl.FLOAT, false, 0, 0);
        gl.bindBuffer(gl.ARRAY_BUFFER, p.wireColBuf);
        gl.vertexAttribPointer(lCol, 3, gl.FLOAT, false, 0, 0);
        gl.drawArrays(gl.LINES, 0, p.wireCount);
      }
    }
  }
}

window.NodeViewer3D = NodeViewer3D;
