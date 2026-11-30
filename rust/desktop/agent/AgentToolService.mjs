import { request, traceTail, traceInfo } from './LocalAgentClient.mjs'

const empty = { type: 'object', properties: {}, additionalProperties: false }
const number = { type: 'number' }
const tetikFields = {
  sensitivity: { type: 'number', minimum: 0.05, maximum: 20 },
  ads_multiplier: { type: 'number', minimum: 0.05, maximum: 5 },
  y_ratio: { type: 'number', minimum: 0.1, maximum: 5 },
  smoothing_ms: { type: 'number', minimum: 0, maximum: 80 },
  carry_ms: { type: 'number', minimum: 0, maximum: 300 },
}
const aimFields = {
  horizontal: number, vertical: number, full_scale_cps: number, left_trigger_gain: number,
  deadzone: number, curve: number, precision_gain: number, fast_turn_gain: number,
  smoothing_ms: number, window_ms: number, invert_y: { type: 'boolean' },
  response_points: { anyOf: [{ type: 'array', items: number, minItems: 3, maxItems: 3 }, { type: 'null' }] },
  tetik: { anyOf: [{ type: 'object', properties: tetikFields, additionalProperties: false }, { type: 'null' }] },
}
export const tools = [
  { name: 'get_settings', description: 'Read current saved profiles, active profile, settings path and calibration. No change.', inputSchema: empty },
  { name: 'get_status', description: 'Read live mapper status, applied aim, full-deflection count and native latency histograms. No change.', inputSchema: empty },
  { name: 'export_settings', description: 'Write a unique backup of all current settings. Returns the backup path.', inputSchema: empty },
  { name: 'patch_aim', description: 'Apply a partial calibration patch to the current active profile. Existing fields and other profiles are preserved. Saves the patch and requests the live runtime to apply it if connected. Check applied in the result.', inputSchema: { type: 'object', properties: { patch: { type: 'object', properties: aimFields, additionalProperties: false, minProperties: 1 } }, required: ['patch'], additionalProperties: false } },
  { name: 'set_enabled', description: 'Enable or disable translation in an already connected mapper. Does not launch the mapper or inject input.', inputSchema: { type: 'object', properties: { enabled: { type: 'boolean' } }, required: ['enabled'], additionalProperties: false } },
  { name: 'trace_info', description: 'Find local diagnostic trace files and their sizes. No change.', inputSchema: empty },
  { name: 'trace_tail', description: 'Read up to 1000 recent diagnostic JSONL records including raw mouse deltas, right-stick output, LT, and timing. Use previous=true for the previous rotated file.', inputSchema: { type: 'object', properties: { lines: { type: 'integer', minimum: 1, maximum: 1000, default: 200 }, previous: { type: 'boolean', default: false } }, additionalProperties: false } },
]
export async function callTool(name, args = {}) {
  if (name === 'trace_info') return traceInfo()
  if (name === 'trace_tail') return traceTail(args)
  if (!tools.some(tool => tool.name === name)) throw new Error('Unknown tool: ' + name)
  return request(name, args)
}
