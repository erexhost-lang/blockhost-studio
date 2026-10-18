// src/lib/models.ts

export interface ModelOption {
  id: string;
  name: string;
  provider: string;
  badge?: string;
  description: string;
  isCustom?: boolean;
}

export interface CustomModelConfig {
  apiKey: string;
  baseUrl: string;
  model: string;
  label?: string;
}

export const BLOCKHOST_MODELS: ModelOption[] = [
  {
    id: 'openrouter/free',
    name: 'OpenRouter Auto (Free)',
    provider: 'OpenRouter',
    badge: 'Free',
    description: 'Automatically routes to the fastest free frontier model',
  },
  {
    id: 'nvidia/nemotron-3-super-120b-a12b:free',
    name: 'Nemotron 3 Super 120B',
    provider: 'NVIDIA',
    badge: 'Free',
    description: '120B MoE frontier coding & reasoning model (Free tier)',
  },
  {
    id: 'anthropic/claude-3.5-sonnet',
    name: 'Claude 3.5 Sonnet',
    provider: 'Anthropic',
    badge: 'Popular',
    description: 'Fast, accurate, and industry-standard for coding & UI',
  },
  {
    id: 'anthropic/claude-3.7-sonnet',
    name: 'Claude 3.7 Sonnet',
    provider: 'Anthropic',
    badge: 'Next-Gen',
    description: 'Hybrid reasoning and state-of-the-art programming',
  },
  {
    id: 'openai/gpt-4o',
    name: 'GPT-4o',
    provider: 'OpenAI',
    badge: 'Flagship',
    description: 'High-speed multimodal intelligence and accuracy',
  },
  {
    id: 'openai/gpt-4o-mini',
    name: 'GPT-4o Mini',
    provider: 'OpenAI',
    badge: 'Fast',
    description: 'Lightweight & cost-efficient for rapid UI tweaks',
  },
  {
    id: 'deepseek/deepseek-chat',
    name: 'DeepSeek V3',
    provider: 'DeepSeek',
    badge: 'Efficient',
    description: 'Ultra-fast, high intelligence, and cost-effective',
  },
  {
    id: 'deepseek/deepseek-r1',
    name: 'DeepSeek R1',
    provider: 'DeepSeek',
    badge: 'Reasoning',
    description: 'Deep chain-of-thought reasoning for complex bugs',
  },
  {
    id: 'meta-llama/llama-3.3-70b-instruct',
    name: 'Llama 3.3 70B',
    provider: 'Meta',
    badge: 'Open',
    description: 'Frontier open-weights foundation model',
  },
  {
    id: 'qwen/qwen-2.5-coder-32b-instruct',
    name: 'Qwen 2.5 Coder',
    provider: 'Alibaba',
    badge: 'Code',
    description: 'Specialized programming and code completion model',
  },
];

export const DEFAULT_BLOCKHOST_MODEL = 'openrouter/free';

export function getCustomModels(): CustomModelConfig[] {
  if (typeof window === 'undefined') return [];
  try {
    const raw = localStorage.getItem('custom_models');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed;
      }
    }
  } catch {
    // fallback
  }

  // Fallback to legacy single custom model in localStorage
  const legacy = getLegacyCustomModelConfig();
  if (legacy && (legacy.apiKey || legacy.model)) {
    return [legacy];
  }
  return [];
}

function getLegacyCustomModelConfig(): CustomModelConfig | null {
  if (typeof window === 'undefined') return null;
  const apiKey = localStorage.getItem('custom_api_key') || localStorage.getItem('llm_api_key') || '';
  const baseUrl = localStorage.getItem('custom_base_url') || localStorage.getItem('llm_base_url') || '';
  const hasCustomCredentials = Boolean(apiKey || baseUrl);
  const model =
    localStorage.getItem('custom_model_name') ||
    (hasCustomCredentials ? localStorage.getItem('llm_model') || '' : '');
  const label = localStorage.getItem('custom_model_label') || '';

  if (!apiKey && !baseUrl && !model) return null;
  return { apiKey, baseUrl, model, label };
}

export function getCustomModelConfig(modelName?: string): CustomModelConfig | null {
  if (typeof window === 'undefined') return null;
  const models = getCustomModels();
  if (modelName) {
    const match = models.find((m) => m.model.toLowerCase() === modelName.toLowerCase());
    if (match) return match;
  }
  if (models.length > 0) {
    const selected = getSelectedModelId();
    if (selected.startsWith('custom::')) {
      const target = selected.replace('custom::', '').toLowerCase();
      const match = models.find((m) => m.model.toLowerCase() === target);
      if (match) return match;
    }
    return models[0];
  }
  return getLegacyCustomModelConfig();
}

export function saveCustomModelConfig(config: CustomModelConfig) {
  if (typeof window === 'undefined') return;
  const cleanConfig: CustomModelConfig = {
    apiKey: config.apiKey.trim(),
    baseUrl: config.baseUrl.trim(),
    model: config.model.trim() || 'gpt-4o',
    label: config.label?.trim() || undefined,
  };

  const models = getCustomModels();
  const existingIdx = models.findIndex(
    (m) => m.model.toLowerCase() === cleanConfig.model.toLowerCase()
  );
  if (existingIdx >= 0) {
    models[existingIdx] = cleanConfig;
  } else {
    models.push(cleanConfig);
  }
  localStorage.setItem('custom_models', JSON.stringify(models));

  // Maintain active credentials in single keys for backwards compatibility
  localStorage.setItem('custom_api_key', cleanConfig.apiKey);
  localStorage.setItem('custom_base_url', cleanConfig.baseUrl);
  localStorage.setItem('custom_model_name', cleanConfig.model);
  if (cleanConfig.label) {
    localStorage.setItem('custom_model_label', cleanConfig.label);
  } else {
    localStorage.removeItem('custom_model_label');
  }

  // Backwards compatibility with legacy keys
  localStorage.setItem('llm_api_key', cleanConfig.apiKey);
  localStorage.setItem('llm_base_url', cleanConfig.baseUrl);
  localStorage.setItem('llm_model', cleanConfig.model);
}

export function removeCustomModel(modelName: string) {
  if (typeof window === 'undefined') return;
  const target = modelName.toLowerCase();
  const models = getCustomModels().filter((m) => m.model.toLowerCase() !== target);
  localStorage.setItem('custom_models', JSON.stringify(models));

  if (models.length > 0) {
    const first = models[0];
    localStorage.setItem('custom_api_key', first.apiKey);
    localStorage.setItem('custom_base_url', first.baseUrl);
    localStorage.setItem('custom_model_name', first.model);
    if (first.label) localStorage.setItem('custom_model_label', first.label);
    else localStorage.removeItem('custom_model_label');
    localStorage.setItem('llm_api_key', first.apiKey);
    localStorage.setItem('llm_base_url', first.baseUrl);
    localStorage.setItem('llm_model', first.model);
  } else {
    clearCustomModelConfig();
  }
}

export function clearCustomModelConfig() {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('custom_models');
  localStorage.removeItem('custom_api_key');
  localStorage.removeItem('custom_base_url');
  localStorage.removeItem('custom_model_name');
  localStorage.removeItem('custom_model_label');
  localStorage.removeItem('llm_api_key');
  localStorage.removeItem('llm_base_url');
  localStorage.removeItem('llm_model');
}

export function getSelectedModelId(): string {
  if (typeof window === 'undefined') return DEFAULT_BLOCKHOST_MODEL;
  return localStorage.getItem('selected_model') || DEFAULT_BLOCKHOST_MODEL;
}

export function saveSelectedModelId(modelId: string) {
  if (typeof window === 'undefined') return;
  localStorage.setItem('selected_model', modelId);
}
