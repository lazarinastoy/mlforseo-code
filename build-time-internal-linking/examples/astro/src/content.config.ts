import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

// The example reads the shared sample posts in ../content/posts. Point `base` at your own folder.
const posts = defineCollection({
  loader: glob({ base: '../content/posts', pattern: '**/*.md' }),
  schema: z.object({
    title: z.string(),
    description: z.string().default(''),
    date: z.coerce.date(),
    category: z.string().default(''),
    tags: z.array(z.string()).default([]),
    aka: z.array(z.string()).default([]), // other names this page goes by, for the mentions index
  }),
});

export const collections = { posts };
