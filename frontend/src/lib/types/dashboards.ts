export interface Dashboard {
  dashboard_id: number;
  dashboard_name: string;
  filename: string;
  created_at: string;
  analysis_results: {
    dashboard_metadata: {
      name: string;
      generated_at: string;
      data_shape: number[];
      total_records: number;
    };
    schema_analysis: any;
    data_analysis: {
      insights: string[];
      metrics: Array<{
        name: string;
        formula: string;
        value: string;
      }>;
      charts: Array<{
        type: string;
        x: string;
        y: string;
        title: string;
        business_question: string;
        priority: string;
      }>;
    };
    kpis: Array<{
      name: string;
      value: number;
      formula: string;
      method: string;
    }>;
    visualizations: Array<{
      id: string;
      type: string;
      title: string;
      html_content: string;
      business_question: string;
      priority: string;
      config: any;
    }>;
    data_quality: {
      score: number;
      issues: string[];
      suggestions: string[];
    };
    layout_config: any;
    columns_info: any;
  };
}