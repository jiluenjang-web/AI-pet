// 讀 config.yaml：Node 和 Python 共用同一份。.env 只放金鑰。
import { readFile } from 'node:fs/promises';
import { parseEnv } from 'node:util';

// 以前寫在 .env、現在改到 config.yaml 的設定。還留著時提醒，不然改了沒反應會找不到原因。
const moved = {
  GEMINI_VISION_MODEL: 'vision.gemini_model',
  GROQ_VISION_MODEL: 'vision.groq_model',
  HOST: 'web.host',
  PORT: 'web.port',
  HEALTH_ADVICE_BASE_URL: 'handoff.port',
  HEALTH_ADVICE_LABEL: 'handoff.label',
};

async function readText(url) {
  try { return await readFile(url, 'utf8'); } catch (error) { if (error.code === 'ENOENT') return null; throw error; }
}

async function readYaml(url, name) {
  const text = await readText(url);
  if (text === null) return {};
  let parse;
  try { ({ parse } = await import('yaml')); } catch (error) {
    if (error.code === 'ERR_MODULE_NOT_FOUND') throw new Error('少了 yaml 套件，請先在專案根目錄執行 npm install。');
    throw error;
  }
  let data;
  try { data = parse(text); } catch (error) { throw new Error(`${name} 格式不正確，請檢查縮排與冒號：${error.message}`); }
  if (data !== null && (typeof data !== 'object' || Array.isArray(data))) throw new Error(`${name} 的最外層必須是「名稱: 值」。`);
  return data ?? {};
}

export async function loadSettings(root = new URL('../', import.meta.url)) {
  const own = await readYaml(new URL('config.yaml', root), 'config.yaml');
  // 舊的 config.yaml 沒有新欄位時，用範例檔的值補上。
  const example = await readYaml(new URL('config.example.yaml', root), 'config.example.yaml');
  const read = (section, key, fallback) => own[section]?.[key] ?? example[section]?.[key] ?? fallback;
  const text = (section, key, fallback) => String(read(section, key, fallback)).trim();
  const port = (section, fallback) => {
    const value = Number(read(section, 'port', fallback));
    if (!Number.isInteger(value) || value < 1 || value > 65535) throw new Error(`config.yaml 的 ${section}.port 必須是 1 到 65535 的整數。`);
    return value;
  };

  const env = parseEnv(await readText(new URL('.env', root)) ?? '');
  const warnings = Object.entries(moved).filter(([name]) => env[name]?.trim())
    .map(([name, key]) => `.env 的 ${name} 已經不使用，請改 config.yaml 的 ${key}，再把 .env 那一行刪掉。`);
  return {
    host: text('web', 'host', '127.0.0.1'),
    port: port('web', 8766),
    app: {
      model: text('vision', 'gemini_model', ''),
      groqModel: text('vision', 'groq_model', ''),
      healthAdviceBaseUrl: `http://127.0.0.1:${port('handoff', 8767)}`,
      healthAdviceLabel: text('handoff', 'label', '健康建議服務'),
    },
    warnings,
  };
}
