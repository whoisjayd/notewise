// The raw MDX, for server routes only.
const sources = import.meta.glob<string>("../../content/**/*.mdx", {
  eager: true,
  query: "?raw",
  import: "default",
});

export function docsSource(slug: string): string | undefined {
  return sources[`../../content/${slug}.mdx`];
}
