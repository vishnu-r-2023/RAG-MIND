export function extractChatTitle(aiResponse: string): string {
  // Remove markdown headings
  let title = aiResponse
    .replace(/^#{1,6}\s+/gm, "")     // strip ### heading markers
    .replace(/\*\*(.*?)\*\*/g, "$1") // strip bold
    .replace(/\*(.*?)\*/g, "$1")     // strip italic
    .replace(/`(.*?)`/g, "$1")       // strip inline code
    .trim();

  // Take first sentence or first 50 characters
  const firstSentence = title.split(/[.!?]/)[0].trim();
  return firstSentence.length > 6
    ? firstSentence.slice(0, 50)
    : title.slice(0, 50);
}
