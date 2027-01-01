/** pm2's status for the chatbot app, or null when pm2 cannot be read. */
export async function chatbotPm2Status(): Promise<string | null> {
  try {
    const pm2 = (await import('pm2')).default;
    return await new Promise<string | null>((resolve) => {
      pm2.connect((err) => {
        if (err) return resolve(null);
        pm2.describe('chatbot', (e, list) => {
          pm2.disconnect();
          resolve(e ? null : (list?.[0]?.pm2_env?.status ?? null));
        });
      });
    });
  } catch {
    return null;
  }
}
