const fs = require('fs');

const dirs = [
  'app/api/ai',
  'app/api/alerts',
  'app/api/cameras',
  'app/cameras',
  'python-server'
];

dirs.forEach(d => {
  fs.mkdirSync(d, { recursive: true });
  console.log(`Created: ${d}`);
});

console.log('Done');
