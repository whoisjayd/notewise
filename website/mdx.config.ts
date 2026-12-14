// How docs pages (content/**/*.mdx) are compiled.
import mdx from "@mdx-js/rollup";
import rehypeShiki from "@shikijs/rehype";
import { transformerMetaHighlight } from "@shikijs/transformers";
import rehypeSlug from "rehype-slug";
import remarkFrontmatter from "remark-frontmatter";
import remarkGfm from "remark-gfm";
import remarkMdxFrontmatter from "remark-mdx-frontmatter";

interface Node {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: Node[];
  [key: string]: unknown;
}

const text = (node: Node): string => node.value ?? (node.children ?? []).map(text).join("");

/** Export the page's h2 and h3 headings as `toc`, for the contents column. */
function rehypeToc() {
  return (tree: Node) => {
    const toc: { id: string; title: string; depth: number }[] = [];
    const visit = (node: Node) => {
      if (node.tagName === "h2" || node.tagName === "h3") {
        toc.push({
          id: String(node.properties?.id),
          title: text(node),
          depth: node.tagName === "h2" ? 2 : 3,
        });
      }
      node.children?.forEach(visit);
    };
    visit(tree);
    tree.children?.push({
      type: "mdxjsEsm",
      value: "",
      data: {
        estree: {
          type: "Program",
          sourceType: "module",
          body: [
            {
              type: "ExportNamedDeclaration",
              specifiers: [],
              source: null,
              declaration: {
                type: "VariableDeclaration",
                kind: "const",
                declarations: [
                  {
                    type: "VariableDeclarator",
                    id: { type: "Identifier", name: "toc" },
                    init: {
                      type: "CallExpression",
                      optional: false,
                      callee: {
                        type: "MemberExpression",
                        object: { type: "Identifier", name: "JSON" },
                        property: { type: "Identifier", name: "parse" },
                        computed: false,
                        optional: false,
                      },
                      arguments: [{ type: "Literal", value: JSON.stringify(toc) }],
                    },
                  },
                ],
              },
            },
          ],
        },
      },
    });
  };
}

export function docsMdx() {
  const plugin = mdx({
    remarkPlugins: [remarkFrontmatter, remarkMdxFrontmatter, remarkGfm],
    rehypePlugins: [
      rehypeSlug,
      rehypeToc,
      [
        rehypeShiki,
        {
          themes: { light: "github-light-default", dark: "github-dark-default" },
          // After the language on a fence: the file it belongs to, then {lines} to mark.
          transformers: [
            transformerMetaHighlight(),
            {
              pre(this: { options: { lang: string; meta?: { __raw?: string } } }, node: Node) {
                const meta = this.options.meta?.__raw ?? "";
                const file = meta.replace(/\{[\d,-]*\}/, "").trim();
                node.properties = { ...node.properties, "data-file": file || this.options.lang };
              },
            },
          ],
        },
      ],
    ],
  });
  const transform = plugin.transform!;
  return {
    ...plugin,
    enforce: "pre" as const,
    // `?raw` imports want the source text, which the MDX plugin would compile.
    transform(code: string, id: string) {
      return id.includes("?raw") ? undefined : transform.call(this, code, id);
    },
  };
}
