store.mateo_sensor_offline_stopped = false;
store.mateo_sensor_offline_hard_off = false;

function mateoSceneCycle(permitted, extra) {
  if (!c.use_scene_cycle) return null;
  const cycleMs = (c.scene_cycle_minutes || 30) * 60 * 1000;
  const sceneUntil = store.mateo_scene_until;
  summary.scene_cycle_minutes = c.scene_cycle_minutes || 30;
  if (sceneUntil && now < sceneUntil) {
    summary.status = "no_change";
    summary.reason = "scene_cycle_active";
    summary.scene_until = new Date(sceneUntil).toISOString();
    return [{ json: { summary, should_send: false, started_ms: now, ...extra } }];
  }
  if (sceneUntil && now >= sceneUntil) {
    store.mateo_scene_until = null;
    if (ac.switch_on) {
      summary.commands = [{ code: "switch", value: false }];
      summary.status = "scene_cycle_off";
      summary.reason = "scene_cycle_end";
      return buildSend(summary, summary.commands, permitted, extra);
    }
  }
  if (!summary.in_window || t == null) return null;
  if (t >= c.min_c) {
    if (ac.switch_on) {
      summary.commands = [{ code: "switch", value: false }];
      summary.status = "auto_off";
      summary.reason = "temp_not_below_21";
      return buildSend(summary, summary.commands, permitted, extra);
    }
    summary.status = "no_change";
    summary.reason = "temp_not_below_21";
    return [{ json: { summary, should_send: false, started_ms: now, ...extra } }];
  }
  store.mateo_scene_until = now + cycleMs;
  summary.scene_until = new Date(store.mateo_scene_until).toISOString();
  const sid = String(c.tap_to_run_scene_id || "").trim();
  if (sid) {
    const home = c.tap_to_run_home_id || 169957682;
    summary.status = "scene_trigger";
    summary.reason = "tap_to_run_api";
    summary.scene_id = sid;
    return [
      {
        json: {
          summary,
          should_send: permitted,
          access_token: $("Tuya Token").first().json.result.access_token,
          tuya_method: "POST",
          tuya_path: "/v1.0/homes/" + home + "/scenes/" + sid + "/trigger",
          tuya_body: "{}",
          started_ms: now,
          ...extra,
        },
      },
    ];
  }
  summary.commands = [{ code: "temp", value: c.scene_target_c || 22 }];
  summary.status = "scene_emulation_start";
  summary.reason = c.scene_name || "calefa_habmatute_30min";
  store.mateo_ac_auto_off_at = null;
  return buildSend(summary, summary.commands, permitted, extra);
}

if (!c.use_scene_cycle) {
  if (t != null && t >= c.min_c && ac.switch_on) {
    summary.commands = [{ code: "switch", value: false }];
    summary.status = "auto_off";
    summary.reason = "temp_not_below_21";
    return buildSend(summary, summary.commands, permitted, { reading_ms: ts, started_ms: now });
  }

  if (autoOffDue) {
    summary.auto_off_due = true;
    if (ac.switch_on) {
      summary.commands = [{ code: "switch", value: false }];
      summary.status = "auto_off";
      summary.reason = "session_20min";
      summary.auto_off_minutes = 20;
      return buildSend(summary, summary.commands, permitted, { reading_ms: ts, started_ms: now });
    }
    store.mateo_ac_auto_off_at = null;
    summary.status = "no_change";
    summary.reason = "auto_off_timer_already_off";
    return [{ json: { summary, should_send: false, reading_ms: ts, started_ms: now } }];
  }

  if (ac.switch_on && t != null && t < c.min_c && !store.mateo_ac_auto_off_at) {
    store.mateo_ac_auto_off_at = now + 20 * 60 * 1000;
    summary.auto_off_at = new Date(store.mateo_ac_auto_off_at).toISOString();
    summary.auto_off_minutes = 20;
    summary.status = "no_change";
    summary.reason = "session_timer_started";
    return [{ json: { summary, should_send: false, reading_ms: ts, started_ms: now } }];
  }

  if (ac.switch_on && !offAtPending) {
    summary.reason = "already_on_no_timer";
  }

  summary.commands = planOne(t, rawState, localMinutes);
  summary.status = summary.commands.length ? "commands_required" : "no_change";
  summary.reason = !summary.in_window
    ? "outside_window"
    : summary.commands.length
      ? "ac_adjust"
      : ac.switch_on
        ? "already_on"
        : t < c.min_c
          ? "below_" + c.min_c
          : "temperature_not_below_threshold";

  if (summary.commands.length && !permitted) summary.status = "dry_run";

  const should_send = permitted && summary.commands.length > 0;
  return buildSend(summary, summary.commands, should_send, { reading_ms: ts });
}

const sceneOut = mateoSceneCycle(permitted, { reading_ms: ts });
if (sceneOut) return sceneOut;

summary.status = "no_change";
summary.reason = "scene_cycle_unhandled";
return [{ json: { summary, should_send: false, reading_ms: ts, started_ms: now } }];