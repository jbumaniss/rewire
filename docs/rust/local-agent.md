# Local VGT calibration agent

Open the desktop as usual. The native desktop starts a local file-mailbox bridge automatically. The MCP entry point is a separate, unprivileged Node stdio process; no SDK, network listener or new dependency is required.

## Register the local MCP server

For clients supporting the usual stdio MCP configuration:

```json
{
  "mcpServers": {
    "rewire-vgt": {
      "command": "node",
      "args": ["C:\\WinProjects\\vgt\\rust\\desktop\\agent\\McpServer.mjs"]
    }
  }
}
```

Use your actual absolute repository path and Node executable if necessary. For a local Codex CLI client, register with `codex mcp add rewire-vgt -- node C:\WinProjects\vgt\rust\desktop\agent\McpServer.mjs` and restart the client session. The stdio server implements the legacy MCP initialize/tools handshake through protocol revision 2025-11-25. Use a compatible local MCP client. It is not a cloud connector. The desktop must run under the same Windows user as the agent.

## Workflow

1. Inspect get_settings and get_status.
2. Export settings before experiments.
3. Play a repeatable small, medium and fast mouse movement. Read status and trace_tail after each attempt. trace_info returns full paths for offline analysis.
4. Apply only the necessary fields using patch_aim; e.g. {"patch":{"tetik":{"sensitivity":18,"smoothing_ms":5}}}. The desktop validates, persists and asks the existing runtime to apply the patch without reconnecting; check saved and applied separately. The UI reloads the new persisted revision rather than overwriting it.
5. Verify status/applied_aim and repeat the same movement. set_enabled controls an already connected mapper. F10 remains available independently.

The agent cannot see the game camera from mapper traces; physical feedback, game settings or screen observation are still needed. The Tetik measured calibration remains tied to the published in-game settings.

## Files

- %LOCALAPPDATA%/VirtualGamepadTranslator/profiles.json (canonical complete settings)
- exports/ (unique JSON backups)
- diagnostics/trace.jsonl and trace.previous.jsonl (each up to 16 MiB, rotated)
- agent/endpoint.json (current desktop mailbox descriptor; not a settings file)

Trace records include activation, calibration, raw mouse deltas with capture timestamps/queue age, active tick output vectors, LT state, translation time and changed-report submission time. No keyboard history. The scheduler hands records to a bounded nonblocking queue; disk writes happen on a separate writer. Dropped trace records are counted. Timing aggregates and full-deflection ticks are exposed through get_status.

Logging is currently automatic for connected native sessions. The isolated writer is intended to be controllable from a future Diagnostics panel; no translation algorithm change is required.

## Verify

```powershell
cd C:\WinProjects\vgt\rust\desktop
npm.cmd run agent:test
```

Register MCP, open VGT, call get_settings and get_status. Perform a short motion test, inspect trace_tail, then patch one aim field and verify applied=true and the updated UI. Export/import the complete settings with the mapper disconnected. No automatic external telemetry is sent by this bridge.
