import { VisionError } from './model-contract.mjs';

export function modelHttpError(provider, response) {
  const status = response.status;
  const prefix = `${provider} 辨識失敗（HTTP ${status}）：`;
  if ([401, 403].includes(status)) return new VisionError('vision_access_denied', prefix + '金鑰或權限問題。請確認 API 金鑰有效，且帳號有權限使用選定模型。');
  if (status === 404) return new VisionError('vision_model_unavailable', prefix + '模型名稱或資源不存在，或目前無法存取。請確認模型名稱及帳號可用模型。');
  if (status === 429) {
    const seconds = Number(response.headers.get('retry-after'));
    const wait = Number.isFinite(seconds) && seconds > 0 ? `請至少等 ${Math.ceil(seconds)} 秒後再試，或切換其他模型。` : '請檢查用量額度，等待限制解除後再試，或切換其他模型。';
    return new VisionError('vision_quota', prefix + '請求頻率、token 用量或配額超限，不代表照片不合格。' + wait);
  }
  if (status === 503) return new VisionError('vision_upstream', prefix + '服務端暫時無法接單，可能過載、維護或故障。請稍後重試，或切換其他模型。');
  return new VisionError('vision_upstream', prefix + '模型服務未能處理這次請求。請檢查設定；若持續發生，請稍後再試或切換其他模型。');
}
