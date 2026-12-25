/** The agents store "[Narrative unavailable: <error>]" when the language model could not be reached. */
export function narrativeText(narrative: string | null | undefined): string {
  if (!narrative?.trim()) return 'No written summary was saved for this run.';
  return narrative.startsWith('[Narrative unavailable')
    ? 'The written summary could not be produced for this run. The figures on this page are not affected.'
    : narrative;
}
