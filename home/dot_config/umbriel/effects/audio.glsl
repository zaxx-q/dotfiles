// Mirror the spectrum along each edge: bass at the centre, treble at the
// corners. Use the actual ring alpha so silence restores the normal border.
vec4 border(vec2 uv) {
  vec4 ring = umbriel_sample(uv);
  vec2 pos = abs(uv - 0.5) * 2.0;
  float bar = min(pos.x, pos.y) * 32.0;
  float band = floor(bar) / 32.0;
  float level = clamp(1.65 * umbriel_audio_spectrum(band), 0.0, 1.0);
  float gap = smoothstep(0.0, 0.09, min(fract(bar), 1.0 - fract(bar)));

  vec3 accent = umbriel_palette_at(0.25 * band).rgb;
  vec3 light = mix(accent, vec3(1.0), 0.8 * level);
  float d = max(umbriel_border_distance(uv), 0.0);
  float height = 2.0 + 7.0 * level;
  float alpha = gap * level * (1.0 - smoothstep(height - 1.0, height, d));
  return mix(ring, vec4(light, 1.0), alpha);
}
