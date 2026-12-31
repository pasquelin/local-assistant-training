import { existsSync, readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'

const problems = []
const [english, french] = ['docs/en', 'docs/fr'].map(dir => readdirSync(dir).toSorted())
for (const name of english) if (!french.includes(name)) problems.push(`docs/fr/${name} is missing`)
for (const name of french) if (!english.includes(name)) problems.push(`docs/en/${name} is missing`)

const headings = file => (readFileSync(file, 'utf8').match(/^#{1,6} /gm) ?? []).join('')
const pairs = [
  ['README.md', 'README.fr.md'],
  ...english.filter(name => french.includes(name)).map(name => [`docs/en/${name}`, `docs/fr/${name}`]),
]
for (const [one, other] of pairs)
  if (headings(one) !== headings(other)) problems.push(`${one} and ${other} have different sections`)

const files = [
  ...readdirSync('.').filter(name => name.endsWith('.md')),
  ...readdirSync('.github').filter(name => name.endsWith('.md')).map(name => `.github/${name}`),
  ...pairs.slice(1).flat(),
]
for (const file of files)
  for (const [, target] of readFileSync(file, 'utf8').matchAll(/\]\((?!https?:|#)([^)#\s]+)/g))
    if (!existsSync(path.join(path.dirname(file), target))) problems.push(`${file}: broken link ${target}`)

for (const problem of problems) process.stderr.write(`${problem}\n`)
process.exitCode = problems.length ? 1 : 0
