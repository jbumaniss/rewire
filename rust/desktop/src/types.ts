export const buttons = ['South', 'East', 'West', 'North', 'LeftShoulder', 'RightShoulder', 'LeftStick', 'RightStick', 'Menu', 'View', 'Guide', 'DpadUp', 'DpadDown', 'DpadLeft', 'DpadRight'] as const
export type Button = typeof buttons[number]
export type Input = { kind: 'Key' | 'Mouse'; code: number }
export type Control = { kind: 'Button'; control: Button } | { kind: 'LeftUp' | 'LeftDown' | 'LeftLeft' | 'LeftRight' | 'LeftTrigger' | 'RightTrigger' }
export type Binding = { input: Input; control: Control }
export type TetikSettings = { sensitivity: number; ads_multiplier: number; y_ratio: number; smoothing_ms: number; carry_ms: number }
export type Aim = { horizontal: number; vertical: number; full_scale_cps: number; left_trigger_gain: number; deadzone: number; curve: number; response_points: [number, number, number] | null; precision_gain: number; fast_turn_gain: number; smoothing_ms: number; window_ms: number; invert_y: boolean; tetik: TetikSettings | null }
export type Profile = { id: number; name: string; bindings: Binding[]; aim: Aim }
export type Settings = { version: number; active_profile: number; hotkey: number; report_hz: number; profiles: Profile[] }
export const labels: Record<Button, string> = { South: 'A', East: 'B', West: 'X', North: 'Y', LeftShoulder: 'LB', RightShoulder: 'RB', LeftStick: 'LS click', RightStick: 'RS click', Menu: 'Menu', View: 'View', Guide: 'Guide', DpadUp: 'D-pad ↑', DpadDown: 'D-pad ↓', DpadLeft: 'D-pad ←', DpadRight: 'D-pad →' }

export type Phase = 'Stopped' | 'Starting' | 'Disarmed' | 'Active' | 'Stopping' | 'Failed'
export type Timing = { count: number; total_ms: number; max_ms: number; buckets: number[] }
export type Diagnostics = {
  target_hz: number; trace_available: boolean; trace_dropped: number; fine_timer_acquired: boolean; active_ticks: number; motion_ticks: number;
  motion_packets: number; mouse_distance_counts: number; input_queue: Timing; motion_packet_gap: Timing;
  active_tick_interval: Timing; translation: Timing; bridge_submission: Timing; motion_to_report: Timing;
}
export type Snapshot = {
  phase: Phase; error: string | null; buttons: Button[]; left: [number, number]; right: [number, number]
  triggers: [number, number]; input_events: number; changed_reports: number; full_deflection_ticks: number; worst_input_to_report_ms: number
  diagnostics?: Diagnostics
  applied_aim: Aim | null
  keyboard_presses: number; mouse_presses: number; last_press: Input | null
}
export const stoppedSnapshot = (): Snapshot => ({
  phase: 'Stopped', error: null, buttons: [], left: [0, 0], right: [0, 0], triggers: [0, 0],
  input_events: 0, changed_reports: 0, full_deflection_ticks: 0, worst_input_to_report_ms: 0,
  applied_aim: null,
  keyboard_presses: 0, mouse_presses: 0, last_press: null,
})
