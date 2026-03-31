const fs = require('fs');
const path = require('path');

const source = 'c:\\Users\\ASUS\\AppData\\Roaming\\Code\\User\\globalStorage\\github.copilot-chat\\copilot-cli-images\\1774906321238-zyzetx3m.jpg';
const dest = path.join(__dirname, 'public', 'csnmc-logo.jpg');

try {
  fs.copyFileSync(source, dest);
  console.log('✅ Logo copied successfully to public/csnmc-logo.jpg');
} catch (err) {
  console.error('❌ Error copying logo:', err.message);
}
