# Remote Input Service

Fiziksel kumandalardan (USB/Bluetooth) gelen tuşları okuyup ortak olaylara dönüştüren, `uinput` (sanal kumanda) ve WebSocket üzerinden yayınlayan bağımsız Docker servisi. Mevcut uygulamalarda (`stream-score-main` vb.) kod değişikliği gerektirmez.

## Raspberry Pi Kurulumu

1. **`uinput` modülünü açın:**
   ```bash
   sudo modprobe uinput
   grep -qxF 'uinput' /etc/modules || echo 'uinput' | sudo tee -a /etc/modules