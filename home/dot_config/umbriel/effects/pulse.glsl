// Two bright crests follow the focused window's outline. Leave the native ring
// visible between them so that a pulse still reads against the theme accent.
vec4 border(vec2 uv) {
  vec4 ring = umbriel_sample(uv);
  vec2 p = uv - 0.5;
  float phase = 2.0 * atan(p.y, p.x) - 3.5 * umbriel_time;
  float wave = 0.5 + 0.5 * cos(phase);
  float crest = pow(wave, 6.0);
  vec3 accent = umbriel_palette_at(0.0).rgb;
  vec3 light = mix(accent, vec3(1.0), 0.85 * crest);

  float d = max(umbriel_border_distance(uv), 0.0);
  float halo = (0.08 + 0.85 * crest) * exp(-d / 4.5) * (1.0 - smoothstep(9.0, 12.0, d));
  vec3 rim = mix(ring.rgb * 0.55, light * ring.a, wave);
  return vec4(rim, ring.a) + (1.0 - ring.a) * vec4(accent * halo, halo);
}
