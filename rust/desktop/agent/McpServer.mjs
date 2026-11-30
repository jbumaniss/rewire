import { createInterface } from 'node:readline'
import { pathToFileURL } from 'node:url'
import { callTool, tools } from './AgentToolService.mjs'

const versions = ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05']
export async function dispatch(message, invoke = callTool) {
  const id = message?.id ?? null
  const reply = result => ({ jsonrpc: '2.0', id, result })
  const error = (code, message) => ({ jsonrpc: '2.0', id, error: { code, message } })
  if (message?.jsonrpc !== '2.0' || typeof message.method !== 'string') return error(-32600, 'Invalid request')
  if (!Object.hasOwn(message, 'id')) return null
  switch (message.method) {
    case 'initialize': {
      const requested = message.params?.protocolVersion
      return reply({
        protocolVersion: versions.includes(requested) ? requested : versions[0],
        capabilities: { tools: {} },
        serverInfo: { name: 'rewire-vgt', version: '0.1.0' },
        instructions: 'Local mapper diagnostics and calibration. Inspect settings and status before making changes, use a backup for experiments, and verify the applied result.',
      })
    }
    case 'ping': return reply({})
    case 'tools/list': return reply({ tools })
    case 'tools/call':
      try {
        if (typeof message.params?.name !== 'string') return error(-32602, 'Missing tool name')
        const value = await invoke(message.params.name, message.params.arguments ?? {})
        return reply({ content: [{ type: 'text', text: JSON.stringify(value) }] })
      } catch (e) {
        return reply({ isError: true, content: [{ type: 'text', text: String(e.message ?? e) }] })
      }
    default: return error(-32601, 'Method not found')
  }
}

async function serve() {
  const input = createInterface({ input: process.stdin, crlfDelay: Infinity })
  for await (const line of input) {
    let response
    try {
      response = await dispatch(JSON.parse(line))
    } catch {
      response = { jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } }
    }
    if (response) process.stdout.write(JSON.stringify(response) + '\n')
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await serve()
