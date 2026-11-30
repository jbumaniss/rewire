import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dispatch } from './McpServer.mjs'

const request = (method, params = {}) => ({ jsonrpc: '2.0', id: 1, method, params })

test('negotiates a supported protocol and advertises calibration and diagnostics tools', async () => {
  const init = await dispatch(request('initialize', { protocolVersion: '2025-06-18' }))
  assert.equal(init.result.protocolVersion, '2025-06-18')
  const list = await dispatch(request('tools/list'))
  assert.ok(list.result.tools.some(tool => tool.name === 'patch_aim'))
  assert.ok(list.result.tools.some(tool => tool.name === 'trace_tail'))
})

test('tool calls pass partial arguments through and return failures explicitly', async () => {
  const args = { patch: { tetik: { sensitivity: 18 } } }
  const result = await dispatch(request('tools/call', { name: 'patch_aim', arguments: args }), async (name, input) => {
    assert.equal(name, 'patch_aim')
    assert.deepEqual(input, args)
    return { saved: true, applied: true }
  })
  assert.deepEqual(JSON.parse(result.result.content[0].text), { saved: true, applied: true })
  const error = await dispatch(request('tools/call', { name: 'get_status' }), async () => { throw new Error('offline') })
  assert.equal(error.result.isError, true)
  assert.equal(error.result.content[0].text, 'offline')
})

test('notifications receive no reply and unknown methods are rejected', async () => {
  assert.equal(await dispatch({ jsonrpc: '2.0', method: 'notifications/initialized' }), null)
  assert.equal((await dispatch(request('unknown'))).error.code, -32601)
})


test('local file mailbox round-trips and reads diagnostic records', async () => {
  const { mkdtemp, mkdir, writeFile, readFile, readdir, rename, rm } = await import('node:fs/promises')
  const { tmpdir } = await import('node:os')
  const { join } = await import('node:path')
  const { setTimeout: delay } = await import('node:timers/promises')
  const { request: send, traceTail, traceInfo } = await import('./LocalAgentClient.mjs')
  const root = await mkdtemp(join(tmpdir(), 'vgt-agent-'))
  const previous = process.env.LOCALAPPDATA
  process.env.LOCALAPPDATA = root
  try {
    const data = join(root, 'VirtualGamepadTranslator')
    const agent = join(data, 'agent')
    const directory = join(agent, 'session')
    await mkdir(directory, { recursive: true })
    await writeFile(join(agent, 'endpoint.json'), JSON.stringify({ directory, version: 1 }))
    const pending = send('patch_aim', { patch: { tetik: { sensitivity: 18 } } })
    const deadline = Date.now() + 2000
    let name
    while (!name && Date.now() < deadline) {
      name = (await readdir(directory)).find(name => name.startsWith('request-'))
      if (!name) await delay(10)
    }
    assert.ok(name)
    const command = JSON.parse(await readFile(join(directory, name), 'utf8'))
    assert.deepEqual(command, { method: 'patch_aim', arguments: { patch: { tetik: { sensitivity: 18 } } } })
    await rm(join(directory, name))
    const response = join(directory, name.replace('request-', 'response-'))
    await writeFile(response + '.tmp', JSON.stringify({ ok: true, result: { saved: true, applied: true } }))
    await rename(response + '.tmp', response)
    assert.deepEqual(await pending, { saved: true, applied: true })
    assert.deepEqual(await readdir(directory), [])
    const diagnostic = join(data, 'diagnostics')
    await mkdir(diagnostic)
    await writeFile(join(diagnostic, 'trace.jsonl'), '{"kind":"motion","dx":2}\n{"kind":"tick","right":[0.5,0]}\n{"incomplete"')
    assert.equal((await traceInfo()).files.length, 1)
    assert.deepEqual((await traceTail({ lines: 1 })).records, [{ kind: 'tick', right: [0.5, 0] }])
    await assert.rejects(traceTail({ lines: 1001 }))
  } finally {
    if (previous === undefined) delete process.env.LOCALAPPDATA
    else process.env.LOCALAPPDATA = previous
    await rm(root, { recursive: true, force: true })
  }
})
