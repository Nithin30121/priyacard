import { FRAGMENT, VERTEX } from './skyShader'

function compile(gl, type, source) {
  const sh = gl.createShader(type)
  gl.shaderSource(sh, source)
  gl.compileShader(sh)
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(sh)
    gl.deleteShader(sh)
    throw new Error(`Sky shader failed to compile: ${log}`)
  }
  return sh
}

function texture(gl, unit, image, { repeat = false, data = false } = {}) {
  const tex = gl.createTexture()
  gl.activeTexture(gl.TEXTURE0 + unit)
  gl.bindTexture(gl.TEXTURE_2D, tex)
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
  // Data textures (depth, noise) must reach the shader with their exact values.
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, data ? gl.NONE : gl.BROWSER_DEFAULT_WEBGL)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image)
  const wrap = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
  if (repeat) {
    gl.generateMipmap(gl.TEXTURE_2D) // noise tile is power-of-two
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
  } else {
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
  }
  return tex
}

// A small RGBA texture we rewrite every frame from a Uint8Array.
function dataTexture(gl, unit, w, h, data, filter) {
  const tex = gl.createTexture()
  gl.activeTexture(gl.TEXTURE0 + unit)
  gl.bindTexture(gl.TEXTURE_2D, tex)
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, data)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter)
  return tex
}

/**
 * Sets up WebGL on `canvas`. Returns null when WebGL is unavailable so the caller can fall back.
 * images: { sky, color, depth, noise } — decoded HTMLImageElements.
 * clouds: the per-cloud motion field from createCloudField().
 */
export function createSkyRenderer(canvas, images, clouds) {
  const gl =
    canvas.getContext('webgl', {
      alpha: false,
      antialias: false,
      depth: false,
      stencil: false,
      premultipliedAlpha: false,
      preserveDrawingBuffer: false,
      powerPreference: 'high-performance',
    }) || canvas.getContext('experimental-webgl')
  if (!gl) return null

  const highp = gl.getShaderPrecisionFormat(gl.FRAGMENT_SHADER, gl.HIGH_FLOAT)
  const frag = highp && highp.precision > 0 ? FRAGMENT : FRAGMENT.replace('precision highp', 'precision mediump')

  const program = gl.createProgram()
  const vs = compile(gl, gl.VERTEX_SHADER, VERTEX)
  const fs = compile(gl, gl.FRAGMENT_SHADER, frag)
  gl.attachShader(program, vs)
  gl.attachShader(program, fs)
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(`Sky shader failed to link: ${gl.getProgramInfoLog(program)}`)
  }
  gl.useProgram(program)

  // A single triangle that covers the screen.
  const buffer = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  const aPos = gl.getAttribLocation(program, 'aPos')
  gl.enableVertexAttribArray(aPos)
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0)

  const textures = [
    texture(gl, 0, images.sky),
    texture(gl, 1, images.color),
    texture(gl, 2, images.depth, { data: true }),
    texture(gl, 3, images.noise, { repeat: true, data: true }),
  ]
  // 16-bit displacement is split across two bytes, so it must not be blended by the GPU.
  const fieldTex = dataTexture(gl, 4, clouds.w, clouds.h, clouds.field, gl.NEAREST)
  const cloudTex = dataTexture(gl, 5, clouds.w, clouds.h, clouds.info, gl.LINEAR)
  textures.push(fieldTex, cloudTex)

  const upload = (unit, tex, data) => {
    gl.activeTexture(gl.TEXTURE0 + unit)
    gl.bindTexture(gl.TEXTURE_2D, tex)
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, clouds.w, clouds.h, gl.RGBA, gl.UNSIGNED_BYTE, data)
  }

  const u = {}
  for (const name of [
    'uSky', 'uColor', 'uDepth', 'uNoise', 'uField', 'uCloud', 'uFieldSize', 'uRes', 'uView', 'uFocus', 'uSway',
    'uZoom', 'uSpeed', 'uIdle', 'uTime', 'uMotion', 'uImgAspect', 'uPortal',
  ]) {
    u[name] = gl.getUniformLocation(program, name)
  }
  gl.uniform1i(u.uSky, 0)
  gl.uniform1i(u.uColor, 1)
  gl.uniform1i(u.uDepth, 2)
  gl.uniform1i(u.uNoise, 3)
  gl.uniform1i(u.uField, 4)
  gl.uniform1i(u.uCloud, 5)
  gl.uniform2f(u.uFieldSize, clouds.w, clouds.h)
  gl.uniform1f(u.uImgAspect, images.sky.naturalWidth / images.sky.naturalHeight)

  const wrapTime = highp && highp.precision > 0 ? 20000 : 1200

  return {
    gl,
    render(s) {
      if (s.cloudsChanged) {
        upload(4, fieldTex, clouds.field)
        upload(5, cloudTex, clouds.info)
      }
      gl.viewport(0, 0, canvas.width, canvas.height)
      gl.uniform2f(u.uRes, canvas.width, canvas.height)
      gl.uniform2f(u.uView, s.view[0], s.view[1])
      gl.uniform2f(u.uFocus, s.focus[0], s.focus[1])
      gl.uniform2f(u.uSway, s.sway[0], s.sway[1])
      gl.uniform1f(u.uZoom, s.zoom)
      gl.uniform1f(u.uSpeed, s.speed)
      gl.uniform1f(u.uIdle, s.idle)
      gl.uniform1f(u.uTime, s.time % wrapTime)
      gl.uniform1f(u.uMotion, s.motion)
      gl.uniform1f(u.uPortal, s.portal || 0)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    },
    dispose() {
      textures.forEach((t) => gl.deleteTexture(t))
      gl.deleteBuffer(buffer)
      gl.deleteProgram(program)
      gl.deleteShader(vs)
      gl.deleteShader(fs)
    },
  }
}
