declare module 'plotly.js-dist-min' {
  export interface PlotlyTrace {
    type?: string;
    mode?: string;
    name?: string;
    x?: (string | number | null)[];
    y?: (string | number | null)[];
    z?: (number | null)[][];
    labels?: string[];
    values?: number[];
    text?: (string | string[])[] | string[];
    texttemplate?: string;
    textfont?: Record<string, unknown>;
    hovertemplate?: string;
    hovertext?: (string | string[])[];
    marker?: Record<string, unknown>;
    line?: Record<string, unknown>;
    orientation?: 'h' | 'v';
    hole?: number;
    colorscale?: (string | number)[][];
    zmin?: number;
    zmax?: number;
    zmid?: number;
    showscale?: boolean;
    colorbar?: Record<string, unknown>;
    connectgaps?: boolean;
    boxpoints?: string | boolean;
    jitter?: number;
    pointpos?: number;
    fillcolor?: string;
    customdata?: unknown[];
    [key: string]: unknown;
  }

  export interface PlotlyLayout {
    title?: string | Record<string, unknown>;
    font?: Record<string, unknown>;
    paper_bgcolor?: string;
    plot_bgcolor?: string;
    margin?: { l?: number; r?: number; t?: number; b?: number; pad?: number };
    xaxis?: Record<string, unknown>;
    yaxis?: Record<string, unknown>;
    legend?: Record<string, unknown>;
    showlegend?: boolean;
    autosize?: boolean;
    height?: number;
    hovermode?: string | false;
    bargap?: number;
    shapes?: Record<string, unknown>[];
    annotations?: Record<string, unknown>[];
    [key: string]: unknown;
  }

  export interface PlotlyConfig {
    responsive?: boolean;
    displaylogo?: boolean;
    displayModeBar?: boolean | 'hover';
    modeBarButtonsToRemove?: string[];
    toImageButtonOptions?: Record<string, unknown>;
    [key: string]: unknown;
  }

  interface PlotlyStatic {
    react: (
      root: HTMLElement,
      data: PlotlyTrace[],
      layout?: PlotlyLayout,
      config?: PlotlyConfig,
    ) => Promise<HTMLElement>;
    purge: (root: HTMLElement) => void;
    Plots: {
      resize: (root: HTMLElement) => void;
    };
  }

  const Plotly: PlotlyStatic;
  export default Plotly;
}
