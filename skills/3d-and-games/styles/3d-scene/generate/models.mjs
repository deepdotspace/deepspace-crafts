// Search the fal model catalog (through DeepSpace, free): node generate/models.mjs <query>...
import { ds } from './deepspace.mjs';

for (const q of process.argv.slice(2)) {
  const j = await ds('fal/list-models', { q, limit: 40 });
  console.log(`## ${q}`);
  for (const m of j.models ?? []) console.log(m.endpoint_id, '|', m.display_name, '|', m.status);
}
