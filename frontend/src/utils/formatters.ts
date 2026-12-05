import { ModelVariantInfo } from '../types';

export function clampPct(n: number): number {
  return Math.max(0, Math.min(100, n));
}

export function formatModelDescription(variantInfo?: ModelVariantInfo): string {
  if (!variantInfo) {
    return 'Loading model comparison and evaluation metadata from /model-info...';
  }
  const acc = variantInfo.metrics?.accuracy ? `${(variantInfo.metrics.accuracy * 100).toFixed(1)}%` : '';
  const ci = variantInfo.metrics_ci95?.accuracy
    ? ` (95% interval ${(variantInfo.metrics_ci95.accuracy[0] * 100).toFixed(1)}%–${(
        variantInfo.metrics_ci95.accuracy[1] * 100
      ).toFixed(1)}%)`
    : '';
  const families = Array.isArray(variantInfo.compared) ? variantInfo.compared.map(c => c.model).join(', ') : '';
  return `Selected model: ${variantInfo.selected_model} · Test accuracy ${acc}${ci} on the synthetic holdout split. Compared families: ${families}.`;
}
