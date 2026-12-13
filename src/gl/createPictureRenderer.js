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

function shader(gl, type, source) {
  const sh = gl.createShader(type)
  gl.shaderSource(sh, source)
  gl.compileShader(sh)
  return sh
}

// `image` is an ImageBitmap (decoded as it is to be used) or an <img>; `data`: a motion map, whose
// exact values the shader needs
function texture(gl, unit, image, data) {
  const tex = gl.createTexture()
  gl.activeTexture(gl.TEXTURE0 + unit)
  gl.bindTexture(gl.TEXTURE_2D, tex)
  // (for an <img>; an ImageBitmap comes as it was decoded)
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, data ? gl.NONE : gl.BROWSER_DEFAULT_WEBGL)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
  return tex
}

/**
 * Sets up WebGL on `canvas` for `image` and its motion map `map` (each an ImageBitmap or a decoded
 * <img>), drawn with the fragment shader `fragment`. Returns null when WebGL is unavailable: the
 * still picture then shows. Its shaders are built while the page goes on: nothing can be drawn
 * until `built()` says they are ready.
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

  // Building the shaders takes the graphics driver a while (a good part of a second, on some
  // phones). Where the browser can build them alongside the page, it is asked whether they are
  // done rather than waited for.
  const parallel = gl.getExtension('KHR_parallel_shader_compile')
  const vertexShader = shader(gl, gl.VERTEX_SHADER, VERTEX)
  const fragmentShader = shader(gl, gl.FRAGMENT_SHADER, fragment)
  const program = gl.createProgram()
  gl.attachShader(program, vertexShader)
  gl.attachShader(program, fragmentShader)
  gl.linkProgram(program)

  const buf = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, buf)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  texture(gl, 0, image, false)
  texture(gl, 1, map, true)

  // (an <img> gives its own size as natural…, an ImageBitmap as its width and height)
  const maxWidth = image.naturalWidth || image.width // never more pixels than the picture has
  const aspect = (image.naturalHeight || image.height) / maxWidth
  // touch ripples (shaders that have them): the last six, newest replacing oldest
  const ripples = new Float32Array(6 * 4)
  let nextRipple = 0
  // the shader's inputs, once it is built
  let inputs = null

  const finish = () => {
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      const log =
        gl.getShaderInfoLog(fragmentShader) || gl.getShaderInfoLog(vertexShader) || gl.getProgramInfoLog(program)
      throw new Error(`Picture shader failed to build: ${log}`)
    }
    gl.useProgram(program)
    const aPos = gl.getAttribLocation(program, 'aPos')
    gl.enableVertexAttribArray(aPos)
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0)
    gl.uniform1i(gl.getUniformLocation(program, 'uImage'), 0)
    gl.uniform1i(gl.getUniformLocation(program, 'uMap'), 1)
    gl.uniform1f(gl.getUniformLocation(program, 'uAspect'), aspect)
    inputs = {
      time: gl.getUniformLocation(program, 'uTime'),
      wind: gl.getUniformLocation(program, 'uWind'),
      ripples: gl.getUniformLocation(program, 'uRipples[0]') || gl.getUniformLocation(program, 'uRipples'),
    }
  }

  return {
    /** Whether its shaders are built and it can draw. Throws if they could not be built. */
    built() {
      if (inputs) return true
      if (parallel && !gl.getProgramParameter(program, parallel.COMPLETION_STATUS_KHR)) return false
      finish()
      return true
    },
    /** Sizes its pixels for a canvas laid out `width` × `height` CSS pixels. */
    resize(width, height) {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const w = Math.max(1, Math.min(Math.round(width * dpr), maxWidth))
      const h = Math.max(1, Math.round((w * height) / Math.max(width, 1)))
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w
        canvas.height = h
        gl.viewport(0, 0, w, h)
      }
    },
    /** A ripple at (u, v), fractions of the picture, starting now. */
    addRipple(u, v, strength = 1) {
      if (!inputs?.ripples) return
      ripples.set([u, v * aspect, (performance.now() / 1000) % 900, strength], nextRipple * 4)
      nextRipple = (nextRipple + 1) % 6
    },
    render(seconds, wind = 0) {
      if (!inputs) return
      // kept to a modest range so the noise stays precise on phones
      gl.uniform1f(inputs.time, seconds % 900)
      gl.uniform1f(inputs.wind, wind)
      if (inputs.ripples) gl.uniform4fv(inputs.ripples, ripples)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    },
    dispose() {
      gl.getExtension('WEBGL_lose_context')?.loseContext()
    },
  }
}
