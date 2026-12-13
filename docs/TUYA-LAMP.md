# Tuya lamp setup / Configurar a lâmpada Tuya

**[English](#english)** · **[Português](#português)**

---

## English

Tuya bulbs (Smart Life, Tuya Smart and many white-label apps, such as Tramontina T-Smart) can be controlled on the local network,
but every command must be encrypted with the bulb's **local key**. The key is only available from the Tuya cloud, through a free
developer project linked to your app account. You do this once; afterwards the apps talk to the bulb directly, without the cloud.

### 1. Pair the bulb in **Smart Life**
The QR code used in step 3 is only accepted by **Smart Life** or **Tuya Smart**. White-label apps (T-Smart, for example) read it but
report "QR code expired". If the bulb is in another app, remove it there, put it in pairing mode (switch it off/on 3 times until it
blinks fast), and add it in Smart Life. The phone must be on 2.4 GHz Wi-Fi.

### 2. Create a cloud project
1. Sign up at [platform.tuya.com](https://platform.tuya.com) (free).
2. **Cloud → Development → Create Cloud Project**. Industry: *Smart Home*. Development method: *Smart Home*.
3. **Data center: the one of your app account.** Brazil and most of Latin America are on **Eastern America** (Tuya moved them from
   Western America in 2025); check the "App account data center distribution" link on the QR dialog if unsure.
   The free plan allows only one data center per project; change it in **Overview → Edit**.
4. **Service API** tab: make sure *IoT Core* and *Authorization Token Management* are authorized.

### 3. Link your app account
**Devices → Link App Account → Add App Account → Tuya App Account Authorization.** A QR code appears.
In Smart Life open the **Me** tab and tap the **scan icon in the top-right corner** (do not use the phone camera; it turns the code
into a link asking you to install an app). Confirm. The account appears in the list with its devices.

### 4. Get the key
Copy **Access ID** and **Access Secret** from the project's **Overview** and run, in your own terminal:

```bash
.venv/bin/python configurar_lampada.py ACCESS_ID ACCESS_SECRET
```

The script tries every data center, lists the devices, finds the bulb on your network and writes `~/.config/luzes/config.json`
(id, IP, local key, protocol version; permission 600). The cloud credentials are kept in `~/.config/luzes/tuya_nuvem.json` (600),
so next time you can run it with no arguments.

The bulb must be powered and on the same network as the PC. **Re-pairing the bulb changes its local key**: run the script again.

### 5. Test

```bash
.venv/bin/python lampada.py "Arco-íris" 5     # 5 s of rainbow
```

or open **Lâmpada controlador**.

---

## Português

Lâmpadas Tuya (Smart Life, Tuya Smart e aplicativos de outras marcas, como o T-Smart da Tramontina) podem ser controladas pela rede
local, mas cada comando precisa ser criptografado com a **chave local** da lâmpada. Essa chave só sai da nuvem da Tuya, por um
projeto de desenvolvedor gratuito vinculado à sua conta do aplicativo. É feito uma vez só; depois os aplicativos falam direto com a
lâmpada, sem a nuvem.

### 1. Parear a lâmpada no **Smart Life**
O QR do passo 3 só é aceito pelo **Smart Life** ou pelo **Tuya Smart**. Aplicativos de outras marcas (o T-Smart, por exemplo) leem
o código, mas respondem "código expirou". Se a lâmpada estiver em outro aplicativo, remova-a de lá, coloque-a em modo de pareamento
(desligar e ligar 3 vezes até piscar rápido) e adicione no Smart Life. O celular precisa estar no Wi-Fi de 2,4 GHz.

### 2. Criar o projeto na nuvem
1. Crie uma conta em [platform.tuya.com](https://platform.tuya.com) (grátis).
2. **Cloud → Development → Create Cloud Project**. Industry: *Smart Home*. Development method: *Smart Home*.
3. **Data center: o da sua conta do aplicativo.** O Brasil e quase toda a América Latina ficam no **Eastern America** (a Tuya os
   mudou de Western America em 2025); na dúvida, veja o link "App account data center distribution" na janela do QR.
   O plano gratuito permite só um centro de dados por projeto; troque em **Overview → Edit**.
4. Aba **Service API**: confira se *IoT Core* e *Authorization Token Management* estão autorizados.

### 3. Vincular a conta do aplicativo
**Devices → Link App Account → Add App Account → Tuya App Account Authorization.** Aparece um QR.
No Smart Life abra a aba **Eu** e toque no **ícone de leitura no canto superior direito** (não use a câmera do celular: ela transforma
o código num link que manda instalar um aplicativo). Confirme. A conta aparece na lista com os aparelhos.

### 4. Obter a chave
Copie o **Access ID** e o **Access Secret** da página **Overview** do projeto e rode, no seu terminal:

```bash
.venv/bin/python configurar_lampada.py ACCESS_ID ACCESS_SECRET
```

O script testa todos os centros de dados, lista os aparelhos, acha a lâmpada na rede e grava `~/.config/luzes/config.json`
(id, IP, chave local, versão do protocolo; permissão 600). As chaves da nuvem ficam em `~/.config/luzes/tuya_nuvem.json` (600),
então da próxima vez basta rodar sem argumentos.

A lâmpada precisa estar ligada e na mesma rede do computador. **Parear a lâmpada de novo troca a chave local**: rode o script outra vez.

### 5. Testar

```bash
.venv/bin/python lampada.py "Arco-íris" 5     # 5 s de arco-íris
```

ou abra o **Lâmpada controlador**.
