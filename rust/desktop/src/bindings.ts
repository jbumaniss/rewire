import { buttons, labels } from './types'
import type { Control, Input } from './types'
export const axisControls = ['LeftUp', 'LeftDown', 'LeftLeft', 'LeftRight', 'LeftTrigger', 'RightTrigger'] as const
const axisLabels: Record<typeof axisControls[number], string> = {
  LeftUp: 'LS ↑', LeftDown: 'LS ↓', LeftLeft: 'LS ←', LeftRight: 'LS →', LeftTrigger: 'LT', RightTrigger: 'RT',
}
export const targets: { control: Control; label: string }[] = [
  ...buttons.map(b => ({ control: { kind: 'Button' as const, control: b }, label: labels[b] })),
  ...axisControls.map(c => ({ control: { kind: c }, label: axisLabels[c] })),
]
export const controlValue = (control: Control): string => control.kind === 'Button' ? 'Button:' + control.control : control.kind
export const controlLabel = (control: Control): string => control.kind === 'Button' ? labels[control.control] : axisLabels[control.kind]
export const sameInput = (a: Input, b: Input): boolean => a.kind === b.kind && a.code === b.code
export function inputLabel(input: Input): string {
  const { kind, code } = input
  if (kind === 'Mouse') return ['','L-click','R-click','Middle','Side 1','Side 2'][code] ?? 'Mouse'
  if ((code >= 65 && code <= 90) || (code >= 48 && code <= 57)) return String.fromCharCode(code)
  if (code >= 112 && code <= 135) return 'F' + (code - 111)
  return ({ 8:'Backspace',13:'Enter',20:'Caps',32:'Space',27:'Esc',9:'Tab',160:'L Shift',161:'R Shift',162:'L Ctrl',163:'R Ctrl',37:'←',38:'↑',39:'→',40:'↓',186:';',187:'=',188:',',189:'-',190:'.',191:'/',192:'`',219:'[',220:'\\',221:']',222:"'" } as Record<number,string>)[code] ?? 'VK ' + code
}
export function reservedInput(input: Input, hotkey: number): boolean {
  return input.kind === 'Key' && (input.code === hotkey || [16,17,18,164,165,91,92].includes(input.code))
}
export function keyboardCode(event: KeyboardEvent): number | undefined {
  const special: Record<string, number> = { Space:32, Enter:13, Escape:27, Tab:9, Backspace:8, CapsLock:20, ArrowLeft:37, ArrowUp:38, ArrowRight:39, ArrowDown:40, ShiftLeft:160, ShiftRight:161, ControlLeft:162, ControlRight:163, Semicolon:186, Equal:187, Comma:188, Minus:189, Period:190, Slash:191, Backquote:192, BracketLeft:219, Backslash:220, BracketRight:221, Quote:222 }
  if (/^[a-z0-9]$/i.test(event.key)) return event.key.toUpperCase().charCodeAt(0)
  if (/^F([1-9]|1[0-9]|2[0-4])$/.test(event.key)) return 111 + Number(event.key.slice(1))
  return special[event.code]
}
