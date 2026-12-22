import { selectAll, selectOne } from 'css-select';
import { textContent } from 'domutils';
import { parseDocument } from 'htmlparser2';

export interface TrendlyneChecklistItem {
  question: string;
  answer: boolean;
}

export interface TrendlyneChecklistResult {
  score: number;
  total: number;
  yesCount: number;
  insight?: string;
  checklistData: Record<string, TrendlyneChecklistItem[]>;
}

/**
 * Parses the server-rendered HTML from
 * https://kayal.trendlyne.com/clientapi/kayal/content/checklist-bypk/{tlid}
 * (despite the "clientapi" path segment, this returns HTML, not JSON).
 */
export function parseChecklistHtml(html: string): TrendlyneChecklistResult | null {
  const checklistData: Record<string, TrendlyneChecklistItem[]> = {};
  let yesCount = 0;
  let total = 0;

  for (const header of selectAll('.checklist-content-header', parseDocument(html))) {
    // The category name is the header's own text, without the nested count-badge
    // span (`.stock-checklist-header`).
    const categoryName = textContent(header.children.filter(c => !('name' in c && c.name === 'span'))).trim();
    if (!categoryName || !header.parent) continue;

    const items: TrendlyneChecklistItem[] = [];
    // header.parent: div.p-y-1.col-xs-12 wrapping this category
    for (const insight of selectAll('.checklist-content-insight', header.parent)) {
      const text = (selector: string) => {
        const el = selectOne(selector, insight);
        return el ? textContent(el).trim() : '';
      };
      const question = text('.checklist-content-insight-question');
      if (!question) continue;
      const answer = text('.sprite-checklist-check').toUpperCase().includes('YES');
      items.push({ question, answer });
      total += 1;
      if (answer) yesCount += 1;
    }

    if (items.length > 0) {
      checklistData[categoryName] = items;
    }
  }

  if (total === 0) return null;

  return {
    score: Math.round((yesCount / total) * 1000) / 10,
    total,
    yesCount,
    checklistData,
  };
}
