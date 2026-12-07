import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout } from 'node:timers/promises';

export default async function startServer() {
  const port = process.env.CLOUDBRIDGE_TEST_PORT || '8010';
  const healthUrl = 'http://127.0.0.1:' + port + '/api/health';
  const existing = await fetch(healthUrl, { signal: AbortSignal.timeout(800) }).catch(() => null);
  if (existing) throw new Error('Test port ' + port + ' is in use. Choose CLOUDBRIDGE_TEST_PORT.');

  const child = spawn(process.env.CLOUDBRIDGE_PYTHON || 'python',
    ['-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', port],
    { cwd: new URL('../../', import.meta.url), stdio: ['ignore', 'ignore', 'pipe'] });
  let output = '';
  child.stderr.setEncoding('utf8').on('data', chunk => { output = (output + chunk).slice(-4000); });
  let spawnError: Error | undefined;
  child.on('error', error => { spawnError = error; });

  async function stop() {
    if (child.pid && child.exitCode === null && child.signalCode === null) {
      const exited = once(child, 'exit');
      child.kill();
      await exited;
    }
  }

  try {
    for (let attempt = 0; attempt < 40; attempt++) {
      if (spawnError || child.exitCode !== null) throw new Error(spawnError?.message || output);
      const health = await fetch(healthUrl, { signal: AbortSignal.timeout(800) }).catch(() => null);
      if (health?.ok) return stop;
      await setTimeout(150);
    }
    throw new Error('Local test server did not respond. ' + output);
  } catch (error) {
    await stop();
    throw error;
  }
}
