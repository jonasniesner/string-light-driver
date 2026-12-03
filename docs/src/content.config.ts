import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

export const collections = {
  docs: defineCollection({
    loader: glob({ pattern: '**/*.{md,mdx}', base: './src/content/docs' }),
    schema: z.object({
      title: z.string(),
      description: z.string().optional(),
      // false: no on-page contents column (full-width tools such as the schematic viewer)
      tableOfContents: z.boolean().default(true),
      wide: z.boolean().default(false),
    }),
  }),
};
