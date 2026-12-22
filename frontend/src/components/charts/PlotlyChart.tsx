import { useEffect, useRef, useState } from 'react';
import type { PlotlyConfig, PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { Loader2 } from 'lucide-react';
import { cn } from '@/utils/cn';

interface PlotlyChartProps {
  data: PlotlyTrace[];
  layout?: PlotlyLayout;
  config?: PlotlyConfig;
  height?: number;
  className?: string;
  ariaLabel?: string;
}

type PlotlyModule = typeof import('plotly.js-dist-min');
let plotlyModulePromise: Promise<PlotlyModule> | null = null;

function loadPlotly(): Promise<PlotlyModule> {
  if (!plotlyModulePromise) {
    plotlyModulePromise = import('plotly.js-dist-min');
  }
  return plotlyModulePromise;
}

const DEFAULT_LAYOUT: PlotlyLayout = {
  font: {
    family: '"DM Sans", ui-sans-serif, system-ui, -apple-system, sans-serif',
    color: '#3D4A45',
    size: 12,
  },
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor: '#FFFFFF',
  margin: { l: 56, r: 24, t: 28, b: 48 },
  autosize: true,
};

const DEFAULT_CONFIG: PlotlyConfig = {
  responsive: true,
  displaylogo: false,
  displayModeBar: 'hover',
  modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'],
};

export function PlotlyChart({
  data,
  layout,
  config,
  height = 340,
  className,
  ariaLabel = 'Interactive chart',
}: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let plotlyInstance: PlotlyModule['default'] | null = null;
    const node = containerRef.current;
    if (!node) return;

    const renderChart = async () => {
      try {
        const mod = await loadPlotly();
        if (cancelled || !containerRef.current) return;
        plotlyInstance = mod.default;

        const mergedLayout: PlotlyLayout = {
          ...DEFAULT_LAYOUT,
          ...layout,
          height,
          font: {
            ...DEFAULT_LAYOUT.font,
            ...layout?.font,
          },
          margin: {
            ...DEFAULT_LAYOUT.margin,
            ...layout?.margin,
          },
        };
        const mergedConfig: PlotlyConfig = {
          ...DEFAULT_CONFIG,
          ...config,
        };

        await plotlyInstance.react(containerRef.current, data, mergedLayout, mergedConfig);
        if (!cancelled) {
          setIsLoading(false);
          setLoadError(null);
        }
      } catch {
        if (!cancelled) {
          setIsLoading(false);
          setLoadError('Unable to initialize the interactive chart library.');
        }
      }
    };

    void renderChart();

    const resizeObserver = new ResizeObserver(() => {
      if (plotlyInstance && containerRef.current) {
        try {
          plotlyInstance.Plots.resize(containerRef.current);
        } catch {
          // Ignore transient resize race while unmounting.
        }
      }
    });
    resizeObserver.observe(node);

    return () => {
      cancelled = true;
      resizeObserver.disconnect();
    };
  }, [data, layout, config, height]);

  useEffect(() => {
    const node = containerRef.current;
    return () => {
      if (node && plotlyModulePromise) {
        void plotlyModulePromise.then((mod) => {
          try {
            mod.default.purge(node);
          } catch {
            // Safe cleanup.
          }
        });
      }
    };
  }, []);

  if (loadError) {
    return (
      <div
        className={cn(
          'flex items-center justify-center rounded-lg border border-rose-200 bg-rose-50 px-4 text-xs text-rose-700',
          className,
        )}
        style={{ height }}
      >
        {loadError}
      </div>
    );
  }

  return (
    <div className={cn('relative w-full', className)} style={{ minHeight: height }}>
      {isLoading && (
        <div
          role="status"
          aria-live="polite"
          className="absolute inset-0 z-10 flex items-center justify-center gap-2 rounded-xl bg-[#FAF9F6]/90 text-xs text-[#535D57]"
        >
          <Loader2 className="h-4 w-4 animate-spin text-[#28685D]" aria-hidden="true" />
          Loading interactive chart...
        </div>
      )}
      <div ref={containerRef} role="img" aria-label={ariaLabel} className="w-full" />
    </div>
  );
}
