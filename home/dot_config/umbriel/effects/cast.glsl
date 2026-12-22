// With animated = false, Umbriel holds time at zero for a steady amber halo.
vec4 border(vec2 uv) {
  vec4 ring = umbriel_sample(uv);
  float d = max(umbriel_border_distance(uv), 0.0);
  float pulse = 0.75 + 0.20 * sin(umbriel_time * 3.0);
  float glow = pulse * exp(-d / 6.0) * (1.0 - smoothstep(10.0, 16.0, d));
  vec3 amber = vec3(1.0, 0.58, 0.0);
  return ring + (1.0 - ring.a) * vec4(amber * glow, glow);
}
