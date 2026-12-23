import { useCallback } from 'react';

// Hook that returns a smart value formatter
// Rules:
// - Currency: AED prefix, no decimals if |value| >= 100, 2 decimals otherwise
// - Percentage: "%" suffix, no decimals if |value| >= 100, 1 decimal otherwise
// - Plain number: no decimals if |value| >= 100, up to 2 decimals otherwise
export default function useCurrencyFormatter() {
    const formatValue = useCallback((value, { type = 'number', unit = '' } = {}) => {
        const num = Number(value);
        if (isNaN(num)) return 'N/A';

        const absVal = Math.abs(num);
        const effUnit = (unit || '').toLowerCase();
        const effType = (type || '').toLowerCase();

        const isPercent = effType === 'percentage' || effType === 'percent' || effUnit === '%' || effUnit === 'percent' || effUnit === 'percentage';
        const isCurrency = effType === 'currency' || ['currency', 'aed', '$', 'usd', 'eur'].includes(effUnit);

        if (isPercent) {
            const formatted = absVal >= 100
                ? num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
                : num.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
            return `${formatted}%`;
        }

        if (isCurrency) {
            const formatted = absVal >= 100
                ? num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
                : num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            return `AED ${formatted}`;
        }

        // Plain number
        if (absVal >= 100) {
            return num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 0 });
        }
        if (absVal === 0) return '0';
        return num.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
    }, []);

    // Keep backward-compatible alias
    const formatCurrency = useCallback((value, currencySymbol = 'AED') => {
        return formatValue(value, { type: 'currency', unit: currencySymbol });
    }, [formatValue]);

    return { formatValue, formatCurrency };
}
