// Darken one logical row in three. Keep the original window opacity.
vec4 window(vec2 uv) {
  vec4 pixel = umbriel_sample(uv);
  float row = mod(floor(uv.y * umbriel_size.y), 3.0);
  return vec4(pixel.rgb * (row == 0.0 ? 0.62 : 1.0), pixel.a);
}
