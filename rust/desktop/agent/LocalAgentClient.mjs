import { randomUUID } from 'node:crypto'
import { readFile, writeFile, rename, rm, open, stat } from 'node:fs/promises'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

export function dataDirectory() {
  if (!process.env.LOCALAPPDATA) throw new Error('LOCALAPPDATA is missing')
  return join(process.env.LOCALAPPDATA, 'VirtualGamepadTranslator')
}

export async function request(method, args = {}) {
  const endpoint = JSON.parse(await readFile(join(dataDirectory(), 'agent', 'endpoint.json'), 'utf8').catch(() => {
    throw new Error('Open the VGT desktop application first')
  }))
  if (endpoint.version !== 1 || typeof endpoint.directory !== 'string') throw new Error('Unsupported VGT agent bridge')
  const id = randomUUID().replaceAll('-', '')
  const temporary = join(endpoint.directory, 'temporary-' + id)
  const command = join(endpoint.directory, 'request-' + id + '.json')
  const response = join(endpoint.directory, 'response-' + id + '.json')
  try {
    await writeFile(temporary, JSON.stringify({ method, arguments: args }), { flag: 'wx' })
    await rename(temporary, command)
    const deadline = Date.now() + 8000
    while (Date.now() < deadline) {
      try {
        const result = JSON.parse(await readFile(response, 'utf8'))
        if (!result.ok) throw new Error(result.error)
        return result.result
      } catch (error) {
        if (error.code !== 'ENOENT') throw error
      }
      await delay(30)
    }
    throw new Error('Desktop agent request timed out; check mapper status before retrying')
  } finally {
    await Promise.allSettled([temporary, command, response].map(path => rm(path, { force: true })))
  }
}

export async function traceTail({ lines = 200, previous = false } = {}) {
  if (!Number.isInteger(lines) || lines < 1 || lines > 1000) throw new Error('lines must be 1–1000')
  if (typeof previous !== 'boolean') throw new Error('previous must be boolean')
  const path = join(dataDirectory(), 'diagnostics', previous ? 'trace.previous.jsonl' : 'trace.jsonl')
  const file = await open(path, 'r')
  try {
    const { size } = await file.stat()
    const bytes = Math.min(size, 1024 * 1024)
    const start = size - bytes
    const buffer = Buffer.alloc(bytes)
    const { bytesRead } = await file.read(buffer, 0, bytes, start)
    const rows = buffer.subarray(0, bytesRead).toString('utf8').split('\n')
    if (start > 0) rows.shift()
    // The writer can still be appending the final record.
    rows.pop()
    const records = rows.filter(Boolean).slice(-lines).map(row => JSON.parse(row))
    return { path, records, bytes_read: bytesRead }
  } finally {
    await file.close()
  }
}

export async function traceInfo() {
  const directory = join(dataDirectory(), 'diagnostics')
  const files = await Promise.all(['trace.jsonl', 'trace.previous.jsonl'].map(async name => {
    const path = join(directory, name)
    const info = await stat(path).catch(error => {
      if (error.code !== 'ENOENT') throw error
      return null
    })
    return info ? { path, size: info.size, updated: info.mtime.toISOString() } : null
  }))
  return { directory, files: files.filter(Boolean) }
}
