// Copy the dataset snapshots into public/ so Vite serves and bundles them.
//
//   data/manifest.json and the CSV files it lists  ->  public/data/
//   the SQL files it lists                          ->  public/queries/
//
// Runs before `npm run dev` and `npm run build`. Only files named in the
// manifest are copied, and old copies are removed first, so a dataset that
// was dropped does not linger in the build.
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const publicDir = join(root, 'public');
const manifestPath = join(root, 'data', 'manifest.json');

rmSync(join(publicDir, 'data'), { recursive: true, force: true });
rmSync(join(publicDir, 'queries'), { recursive: true, force: true });
mkdirSync(join(publicDir, 'data'), { recursive: true });

if (!existsSync(manifestPath)) {
  writeFileSync(join(publicDir, 'data', 'manifest.json'), JSON.stringify({ datasets: {} }));
  console.warn('sync-data: data/manifest.json not found. The app will show "No data yet". Fetch the datasets first (see README.md).');
  process.exit(0);
}

const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
const datasets = manifest.datasets ?? {};

// A path from the manifest must stay inside data/ or queries/ of this project.
function safeRelative(path, folder) {
  const clean = normalize(String(path));
  if (clean.startsWith('..') || resolve(root, clean) !== join(root, clean) || !clean.startsWith(folder + sep)) {
    throw new Error(`sync-data: "${path}" is not a file under ${folder}/.`);
  }
  return clean;
}

let copied = 0;
for (const [name, entry] of Object.entries(datasets)) {
  const csv = safeRelative(entry.csv_file ?? `data/${name}.csv`, 'data');
  const sql = safeRelative(entry.sql_file ?? `queries/${name}.sql`, 'queries');
  if (!existsSync(join(root, csv))) throw new Error(`sync-data: ${csv} is listed in the manifest but missing.`);
  mkdirSync(dirname(join(publicDir, csv)), { recursive: true });
  cpSync(join(root, csv), join(publicDir, csv));
  if (existsSync(join(root, sql))) {
    mkdirSync(dirname(join(publicDir, sql)), { recursive: true });
    cpSync(join(root, sql), join(publicDir, sql));
  }
  copied += 1;
}
cpSync(manifestPath, join(publicDir, 'data', 'manifest.json'));
console.log(`sync-data: copied ${copied} dataset(s) into public/.`);
