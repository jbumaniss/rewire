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
