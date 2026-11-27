---
name: debug-workflow
description: Diagnose a runtime defect before editing code. Use when something "does not save", "does not work", "does nothing", returns wrong data, or shows an error that does not match the code you are looking at.
---
# Debug workflow

Do not read code first. Establish **which layer failed**, then read only that layer.

## Procedure

1. **Reproduce.** Exact steps, expected, actual. Ask the person reporting it. Do not invent a
   scenario and debug that.
2. **Read both logs.** Application log **and** error log. Clear them, reproduce, read again. One of
   them usually tells a different story than the other.
3. **Locate the boundary.** Answer these in order and stop at the first "no":

   ```text
   Did the request reach the server?      → routing / proxy / client
   Did the handler run?                   → dispatch / auth / middleware
   Did the input arrive as expected?      → parsing / content-type / naming
   Did the write succeed?                 → validation / transaction / constraint
   Did the response leave the server?     → serialization / headers / status
   Did the browser render it?             → JS error / stale asset / selector
   ```

4. **Prove it with one direct call** before changing production code. A CLI invocation, a `curl`, a
   one-line script. If it works directly but not through the app, the defect is in the layer between
   them — and that is a different fix.
5. **Fix the cause named by the evidence.** Trace upstream from the symptom until the cause is
   something you can change once.
6. **Re-run the reproduction** and check both logs again.

## Anti-patterns

- Reading 500 lines of backend code for a frontend symptom.
- Changing three files on a guess "to see if it helps".
- Fixing an unrelated data-integrity bug discovered on the way (note it, do not fix it here).
- Adding logging and never removing it.
- Declaring it fixed because the error stopped appearing.

## Reporting

```
layer:      <client | routing | handler | data | rendering>
evidence:   <log line or command output, quoted>
cause:      <the one thing you changed>
before:     <reproduction result>
after:      <reproduction result>
```
