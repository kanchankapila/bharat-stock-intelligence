import fs from 'node:fs'; import { filingSubject, filingKind, isMajorFiling } from 'file:///D:/Github/bharat-stock-intelligence/n8n/logic.mjs';
const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
fs.writeFileSync(process.argv[3], JSON.stringify(rows.map(r => { const s = filingSubject(r.txt); return { ...r, txt: undefined, kind: s ? filingKind(s).kind : null, subj: s, major: s ? isMajorFiling(r.txt, 'NSE Announcements') : false }; })));
