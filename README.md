# Lua de Yharnam

Editor local de saves de Bloodborne para **Linux e Windows x64**, em português do Brasil. Ajuste os atributos, os Ecos de Sangue, o reforço e a quantidade de itens do primeiro personagem. A revisão reúne as mudanças das quatro abas antes de gravar.

![Aba Personagem com dados fictícios](docs/editor.png)

> **Experimental.** Feche o jogo e faça uma cópia independente da pasta completa de saves antes de editar. Os testes automatizados verificam a gravação, a restauração e a abertura da interface. Eles não validam o carregamento dentro do jogo.

## Abrir o aplicativo

Os pacotes são independentes do Python instalado na máquina. Se você baixou o código-fonte, siga a seção seguinte.

| Sistema | Arquivo | Como abrir |
| --- | --- | --- |
| Windows x64 | `LuaDeYharnam-Windows-x64.exe` | Extraia o arquivo do ZIP de artefatos e abra o executável. |
| Linux x86-64 | `LuaDeYharnam-Linux-x86_64.AppImage` | Dê permissão de execução e abra o AppImage. |

No Linux, execute estes comandos na pasta do arquivo.

```bash
chmod +x LuaDeYharnam-Linux-x86_64.AppImage
./LuaDeYharnam-Linux-x86_64.AppImage
```

Se não houver FUSE, use `./LuaDeYharnam-Linux-x86_64.AppImage --appimage-extract-and-run`. A compatibilidade depende das bibliotecas do sistema, incluindo glibc. O fluxo do GitHub compila em Ubuntu 24.04. O executável do Windows não tem assinatura digital.

## Executar pelo código-fonte

Use Python **3.12 de 64 bits**. Abra um terminal na raiz do projeto. Só é preciso instalar as dependências uma vez por ambiente.

### Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh iniciar-linux.sh
```

Para criar um atalho opcional no menu do Linux, rode `.venv/bin/python instalar_atalho.py`. Refaça o atalho se mover o projeto.

### Windows

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\iniciar-windows.cmd
```

Depois da instalação, também é possível abrir `iniciar-windows.cmd` pelo Explorador de Arquivos. O editor funciona offline nos dois sistemas.

## Editar um personagem

1. Feche o jogo e o emulador. Pause a sincronização de saves se ela estiver ativa.
2. Selecione o perfil **Recomp**, **ShadPS4** ou o perfil do seu sistema (**Windows** ou **Linux**). Se necessário, clique em **Escolher pasta…** e selecione a pasta `SPRJ0005` que contém `userdata0000` e `userdata0010`. O editor memoriza a pasta localmente.
3. Confira o nome, a data e o nível do personagem. Ajuste os atributos ou altere apenas os Ecos de Sangue. Os botões **25**, **50** e **99** mudam todos os atributos de uma vez.
4. Clique em **Salvar alterações** e revise os valores. **Desfazer edições** descarta apenas mudanças pendentes.

O nível corresponde à soma dos seis atributos menos 50. A interface limita cada valor de acordo com a origem do personagem. Mudanças em Vitalidade e Resistência também recalculam vida e vigor. Os bônus são estimados pela proporção gravada no save.

## Armas e inventário

O editor lê os nomes em português do Brasil e as tabelas de limites e encaixes diretamente da sua instalação. Se a detecção automática falhar, abra **Armas** ou **Inventário**, clique em **Pasta do jogo…** e selecione `dvdroot_ps4` ou a pasta que a contém. A pasta do jogo é diferente da pasta de saves. O editor apenas lê os dados do jogo e grava as preferências localmente.

- **Armas** mostra os equipamentos reforçáveis já obtidos e indica os equipados. O intervalo vai de +0 a +10. O editor ajusta os encaixes vazios conforme o nível de reforço e bloqueia reduções que removeriam uma gema equipada. Para reduzir além desse mínimo, retire a gema dentro do jogo e recarregue o save. Registros ambíguos ou com encaixes personalizados ficam protegidos.
- **Inventário** permite ajustar a quantidade de uma pilha existente, de uma unidade até o limite base da tabela. Itens únicos e pilhas acima do limite base ficam bloqueados. Não há criação, exclusão ou transferência de itens. O baú, os itens-chave e os objetos não reconhecidos ficam fora da edição.
- **Maximizar visíveis** ajusta todas as linhas editáveis que correspondem à busca da aba, inclusive as que exigem rolagem. Sem filtro, vale para a lista inteira. Alterar a busca não desfaz edições anteriores. A revisão inclui todas as abas, mesmo quando há um filtro ativo.

![Exemplo com inventário fictício e edição pendente](docs/inventario.png)

## Compatibilidade e recuperação

- O editor reconhece o formato local descompactado e sem criptografia de Bloodborne 1.09, com o primeiro personagem em `userdata0000` e o índice em `userdata0010`. Não edita outros slots nem descriptografa saves de console.
- O editor verifica os nomes dos processos e bloqueia gravações simultâneas. Feche o jogo e o emulador mesmo quando o nome do executável tiver sido alterado.
- Antes de cada gravação, o editor cria um ZIP dos arquivos `userdataNNNN` e `backupNNNN` e verifica os hashes SHA-256. Os backups ficam separados por perfil e pasta de origem. Use **Backups → Abrir pasta** para localizá-los.
  - Linux usa `~/.local/share/lua-de-yharnam/backups/`.
  - Windows usa `%LOCALAPPDATA%\LuaDeYharnam\backups`.
- Na aba **Backups**, clique em **Criar backup agora** para guardar o save em disco sem incluir edições pendentes. Para reverter, selecione o mesmo perfil e a mesma pasta e clique em **Restaurar…** na linha da data desejada. A restauração substitui o primeiro personagem e o índice. Se outros slots mudaram, o editor bloqueia a operação para protegê-los.
- Cada arquivo é substituído individualmente. Uma interrupção entre as duas gravações pode deixar o conjunto inconsistente. Se o editor recusar o save, feche o jogo e recupere a cópia independente da pasta completa.

## Testar e empacotar

`editor.py` e `panels.py` contêm a interface. `system_support.py` trata caminhos, bloqueios e processos. `catalog.py` lê as tabelas, `inventory.py` valida os registros e `savefile.py` gerencia o save e os backups.

Com o ambiente virtual criado, execute os comandos correspondentes ao seu sistema. Para testar sem empacotar, use o Python do ambiente com `-B -m unittest -v`. Os testes usam dados fictícios e pastas temporárias.

**Linux**

```bash
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python -B empacotar.py
```

**Windows**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -B empacotar.py
```

A compilação usa o sistema atual. O script roda os testes, abre a interface em modo de teste, cria o pacote e repete a verificação no executável. Se tudo passar, grava o arquivo e seu SHA-256 em `dist/`. O cálculo permite verificar a integridade do pacote e não substitui uma assinatura digital.

No Linux, o empacotador baixa [appimagetool](https://github.com/AppImage/appimagetool) e [type2-runtime](https://github.com/AppImage/type2-runtime) e confere os hashes informados pelo GitHub. Para usar cópias locais, defina `APPIMAGETOOL` e `APPIMAGE_RUNTIME` com os caminhos absolutos do programa e do runtime x86-64. Esses componentes não são necessários para abrir o editor pelo código.

## GitHub Actions

O arquivo [build.yml](.github/workflows/build.yml) configura jobs separados para Linux e Windows. A execução pode ser manual em **Actions → Testar e empacotar → Run workflow** ou ocorrer em pull requests e envios para `main` ou `master`. Cada job guarda o pacote e o SHA-256 nos artefatos da execução por 14 dias. O fluxo tem permissão de leitura do código e não cria releases, tags ou commits.

Mantenha a pasta `.github` e os arquivos `.gitignore` e `.gitattributes` na raiz do repositório. A pasta `dist/`, o ambiente virtual, os atalhos locais e os saves estão excluídos pelo `.gitignore`. Se estiver usando o envio manual do navegador, deixe os arquivos locais e os executáveis de fora. Não anexe saves ou backups a relatos de erro.

## Referências

As posições dos campos foram conferidas na [tabela do Bloodborne Save Editor, de Noxde](https://github.com/Noxde/Bloodborne-save-editor/blob/main/src-tauri/resources/offsets.json). Os valores de referência de [Vitalidade](https://www.bloodborne-wiki.com/2015/05/vitality.html) e [Resistência](https://www.bloodborne-wiki.com/2015/05/endurance.html) vêm da Bloodborne Wiki.

O formato do inventário foi conferido com o [Bloodborne Save Editor](https://github.com/Noxde/Bloodborne-save-editor/tree/main/src-tauri/src/data_handling) e as definições de encaixes do [Paramdex](https://github.com/soulsmods/Paramdex/blob/master/BB/Defs/WeaponGenParam.xml).

## Licença e aviso legal

O código está sob a licença MIT. Consulte [LICENSE.md](LICENSE.md).

Projeto de fã, não oficial, gratuito e sem fins lucrativos. Não é afiliado, patrocinado nem aprovado pela Sony Interactive Entertainment ou pela FromSoftware. Bloodborne é marca registrada de seus respectivos titulares. O pacote inclui o editor, um ícone original e imagens de demonstração com dados fictícios. Não inclui o jogo ou arquivos de personagens reais.
