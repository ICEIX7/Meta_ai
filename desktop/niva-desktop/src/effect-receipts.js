const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().filter((key) => value[key] !== undefined).map((key) => [key, canonical(value[key])]));
  return value;
}

class EffectReceipts {
  constructor(directory) { this.directory = directory; }
  has(value) {
    const id = createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
    return fs.existsSync(path.join(this.directory, id));
  }
  claim(value) {
    const id = createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
    fs.mkdirSync(this.directory, { recursive: true, mode: 0o700 });
    try {
      const descriptor = fs.openSync(path.join(this.directory, id), 'wx', 0o600);
      try { fs.writeFileSync(descriptor, 'started\n'); fs.fsyncSync(descriptor); }
      finally { fs.closeSync(descriptor); }
    } catch (error) {
      if (error.code === 'EEXIST') throw new Error('Repeated or uncertain desktop effect blocked; inspect actual state before retrying');
      throw error;
    }
    return id;
  }
}

module.exports = { EffectReceipts };
