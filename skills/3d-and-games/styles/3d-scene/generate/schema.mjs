// Print input schema + price for fal endpoints (through DeepSpace, free).
import { ds } from './deepspace.mjs';

for (const id of process.argv.slice(2)) {
  const m = await ds('fal/get-model', { model_id: id });
  if (m.pricing) console.log('PRICE', id, m.pricing.unit_price, m.pricing.unit);
  const schemas = m.openapi?.components?.schemas ?? {};
  const inName = Object.keys(schemas).find((k) => /Input$/.test(k));
  const s = schemas[inName];
  console.log(`\n## ${id} (${inName}) required=${JSON.stringify(s?.required)}`);
  for (const [k, v] of Object.entries(s?.properties ?? {})) {
    const en = v.enum ?? v.anyOf?.flatMap((x) => x.enum ?? []) ?? (v.allOf?.[0]?.$ref ? schemas[v.allOf[0].$ref.split('/').pop()]?.enum : undefined);
    console.log(`  ${k}: ${v.type ?? ''} default=${JSON.stringify(v.default)}${en?.length ? ' enum=' + JSON.stringify(en) : ''} — ${(v.description ?? '').slice(0, 110)}`);
  }
}
