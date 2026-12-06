// Draws one of the shaders in pictureShaders.js over a still picture. The canvas sits exactly on
// top of the picture's <img> and draws only what moves, so the rest of the picture is always the
// browser's own crisp, untouched pixels.

const VERTEX = /* glsl */ `
attribute vec2 aPos;
varying vec2 vUv;
void main() {
  vUv = vec2(aPos.x * 0.5 + 0.5, 0.5 - aPos.y * 0.5); // (0,0) = top left of the picture
  gl_Position = vec4(aPos, 0.0, 1.0);
}
`

function compile(gl, type, source) {
  const sh = gl.createShader(type)
  gl.shaderSource(sh, source)
  gl.compileShader(sh)
  if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(sh)
    gl.deleteShader(sh)
    throw new Error(`Picture shader failed to compile: ${log}`)
  }
  return sh
}

function texture(gl, unit, image, data) {
  const tex = gl.createTexture()
  gl.activeTexture(gl.TEXTURE0 + unit)
  gl.bindTexture(gl.TEXTURE_2D, tex)
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
  // the motion map must reach the shader with its exact values
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, data ? gl.NONE : gl.BROWSER_DEFAULT_WEBGL)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
  return tex
}

/**
 * Sets up WebGL on `canvas` for `image` and its motion map `map` (decoded HTMLImageElements),
 * drawn with the fragment shader `fragment`. Returns null when WebGL is unavailable: the still
 * picture then shows.
 */
export function createPictureRenderer(canvas, image, map, fragment) {
  const gl = canvas.getContext('webgl', {
    alpha: true,
    premultipliedAlpha: true,
    antialias: false,
    depth: false,
    stencil: false,
    powerPreference: 'low-power',
  })
  if (!gl) return null

  const program = gl.createProgram()
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, VERTEX))
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragment))
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(`Picture shader failed to link: ${gl.getProgramInfoLog(program)}`)
  }
  gl.useProgram(program)

  const buf = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, buf)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  const aPos = gl.getAttribLocation(program, 'aPos')
  gl.enableVertexAttribArray(aPos)
  gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0)

  texture(gl, 0, image, false)
  texture(gl, 1, map, true)
  gl.uniform1i(gl.getUniformLocation(program, 'uImage'), 0)
  gl.uniform1i(gl.getUniformLocation(program, 'uMap'), 1)
  gl.uniform1f(gl.getUniformLocation(program, 'uAspect'), image.naturalHeight / image.naturalWidth)
  const uTime = gl.getUniformLocation(program, 'uTime')
  const uWind = gl.getUniformLocation(program, 'uWind')
  // touch ripples (shaders that have them): the last six, newest replacing oldest
  const uRipples = gl.getUniformLocation(program, 'uRipples[0]') || gl.getUniformLocation(program, 'uRipples')
  const ripples = new Float32Array(6 * 4)
  let nextRipple = 0
  const aspect = image.naturalHeight / image.naturalWidth

  // never more pixels than the picture itself has
  const maxWidth = image.naturalWidth

  return {
    resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const w = Math.max(1, Math.min(Math.round(canvas.clientWidth * dpr), maxWidth))
      const h = Math.max(1, Math.round((w * canvas.clientHeight) / Math.max(canvas.clientWidth, 1)))
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w
        canvas.height = h
        gl.viewport(0, 0, w, h)
      }
    },
    /** A ripple at (u, v), fractions of the picture, starting now. */
    addRipple(u, v, strength = 1) {
      if (!uRipples) return
      ripples.set([u, v * aspect, (performance.now() / 1000) % 900, strength], nextRipple * 4)
      nextRipple = (nextRipple + 1) % 6
    },
    render(seconds, wind = 0) {
      // kept to a modest range so the noise stays precise on phones
      gl.uniform1f(uTime, seconds % 900)
      gl.uniform1f(uWind, wind)
      if (uRipples) gl.uniform4fv(uRipples, ripples)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    },
    dispose() {
      gl.getExtension('WEBGL_lose_context')?.loseContext()
    },
  }
}
