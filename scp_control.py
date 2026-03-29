import paramiko
from scp import SCPClient
import os
import getpass
import time
from tqdm import tqdm


HOST = ""
USER = ""
PASSWORD = ""
START_PATH = '/'

sshValidation  = False

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def create_ssh():
    global sshValidation
    HOST = input("Host: ")
    USER = input("User: ")
    PASSWORD = getpass.getpass(f"Senha da {HOST} ")
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(HOST, username=USER, password=PASSWORD)
        sshValidation = True
        return ssh
    except:
        input("Ocorreu um erro de conexão, aperte ENTER"),
        sshValidation = False
  
def list_items(ssh, path):
    # pega TUDO exceto itens invisíveis
    cmd = f'find "{path}" -maxdepth 1'
    stdin, stdout, stderr = ssh.exec_command(cmd)

    dirs = []
    files = []

    for d in stdout.readlines():
        d = d.strip()
        if not d:
            continue

        name = os.path.basename(d)
        if name.startswith("."):
            continue

        if d == path:
            continue

        # checar se é diretório
        if d.endswith("/"):
            d = d[:-1]

        cmd_test = f'test -d "{d}" && echo dir || echo file'
        stdin2, stdout2, stderr2 = ssh.exec_command(cmd_test)
        t = stdout2.read().decode().strip()

        if t == "dir":
            dirs.append(d)
        else:
            files.append(d)

    return dirs, files


def select_path(ssh, base_path):
    current = base_path

    while True:
        clear_screen()
        dirs, files = list_items(ssh, current)

        print(f"\n📁 Pasta atual: {current}\n")
        print("0 - Selecionar esta pasta")

        index_map = []

        # listar pastas
        print("\n📂 Pastas:")
        for d in dirs:
            idx = len(index_map) + 1
            index_map.append(d)
            print(f"{idx} - {os.path.basename(d)}/")

        # listar arquivos
        print("\n📄 Arquivos:")
        for f in files:
            idx = len(index_map) + 1
            index_map.append(f)
            print(f"{idx} - {os.path.basename(f)}")

        print("\nb - Voltar")
        print("x - Sair")

        choice = input("\nEscolha: ").strip()

        if choice == "0":
            return current

        if choice == "b":
            parent = os.path.dirname(current.rstrip("/"))
            current = parent if parent else "/"
            continue

        if choice == "x":
            print("Saindo.")
            exit()

        try:
            idx = int(choice) - 1
            selected = index_map[idx]

            # se for diretório → entra
            cmd = f'test -d "{selected}" && echo dir || echo file'
            stdin, stdout, stderr = ssh.exec_command(cmd)
            t = stdout.read().decode().strip()

            if t == "dir":
                current = selected
            else:
                # arquivo selecionado
                return selected

        except:
            print("Entrada inválida.")
            time.sleep(1)


def get_size(ssh, path):
    cmd = f'test -d "{path}" && du -sb "{path}" || stat -c %s "{path}"'
    stdin, stdout, stderr = ssh.exec_command(cmd)
    out = stdout.read().decode().strip().split()[0]
    return int(out)


def transfer(ssh, remote_path):
    total_size = get_size(ssh, remote_path)
    print(f"Tamanho total: {total_size/1_000_000:.2f} MB\n")

    LOCAL_BASE = input("Digite o caminho local onde salvar os arquivos: ").strip()

    if not LOCAL_BASE:
        print("Nenhuma pasta informada. Cancelou.")
        return

    if not os.path.exists(LOCAL_BASE):
        try:
            os.makedirs(LOCAL_BASE)
        except:
            print("Não consegui criar a pasta.")
            return

    pbar = tqdm(total=total_size, unit='B', unit_scale=True, desc="Copiando")
    last_sent = 0

    def progress(filename, size, sent):
        nonlocal last_sent
        if sent < last_sent:
            last_sent = 0
        delta = sent - last_sent
        if delta > 0:
            pbar.update(delta)
        last_sent = sent

    scp = SCPClient(ssh.get_transport(), progress=progress)

    start = time.time()
    scp.get(remote_path, LOCAL_BASE, recursive=True)
    end = time.time()

    pbar.close()

    elapsed = end - start
    speed = (total_size / 1_000_000) / elapsed if elapsed > 0 else 0

    print("\n=== Transferência concluída ===")
    print(f"Tempo: {elapsed:.2f} s")
    print(f"Tamanho: {total_size/1_000_000:.2f} MB")
    print(f"Velocidade média: {speed:.2f} MB/s")
    print(f"Arquivos foram para: {LOCAL_BASE}\n")


def send(ssh, local_path):
    if not os.path.exists(local_path):
        print("Arquivo/pasta não existe.")
        return

    remote_base = input(f"Digite o caminho remoto ({HOST}) destino: ").strip()
    if not remote_base:
        print("Destino não informado.")
        return

    # tamanho local
    if os.path.isfile(local_path):
        total_size = os.path.getsize(local_path)
    else:
        total_size = 0
        for root, _, files in os.walk(local_path):
            for f in files:
                fp = os.path.join(root, f)
                total_size += os.path.getsize(fp)

    print(f"Tamanho total: {total_size/1_000_000:.2f} MB\n")

    pbar = tqdm(total=total_size, unit='B', unit_scale=True, desc="Enviando")
    last_sent = 0

    def progress(filename, size, sent):
        nonlocal last_sent
        if sent < last_sent:
            last_sent = 0
        delta = sent - last_sent
        if delta > 0:
            pbar.update(delta)
        last_sent = sent

    scp = SCPClient(ssh.get_transport(), progress=progress)

    start = time.time()
    scp.put(local_path, remote_base, recursive=True)
    end = time.time()

    pbar.close()

    elapsed = end - start
    speed = (total_size / 1_000_000) / elapsed if elapsed > 0 else 0

    print("\n=== Upload concluído ===")
    print(f"Tempo: {elapsed:.2f} s")
    print(f"Tamanho: {total_size/1_000_000:.2f} MB")
    print(f"Velocidade média: {speed:.2f} MB/s\n")



def main():
    ssh = create_ssh()
    while sshValidation:
        
        print(f"\n1 - Baixar ({HOST} → PC)")
        print(f"2 - Enviar (PC → {HOST})")
        print("3 - Sair")

        op = input("\nEscolha: ")

        if op == "1":
            remote = select_path(ssh, START_PATH)
            print(f"\nSelecionado: {remote}\n")
            transfer(ssh, remote)

        elif op == "2":
            local = input("Digite o caminho local do arquivo/pasta: ").strip()
            send(ssh, local)

        else:
            print("Opção não identificada, aperte ENTER")
            input()
            clear_screen()

if __name__ == "__main__":
    while True:
        main()
