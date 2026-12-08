# Preparação de origens independentes (não ativar sem homologação)

Usar o mesmo serviço Render e banco existente. Cadastrar os domínios cliente.nowupbrasil.com e lojista.nowupbrasil.com em Custom Domains do serviço nowup. Criar CNAME cliente e lojista apontando para nowup-i9n4.onrender.com no provedor DNS; verificar ambos no Render e conferir HTTPS. Não alterar registros existentes, banco ou serviço de produção para criar um segundo backend.

Flag NOWUP_SPLIT_PWA_ORIGINS=1, padrão desativado. Somente ativar após homologação e aprovação. Os manifestos existentes já têm entradas /app e /app/lojista; os hosts distintos isolam cookies sem Domain, armazenamento e service workers. Manter links públicos anteriores disponíveis.

Esta preparação separa entradas, seleção de cookie do lojista e origem de mutações. Não certifica todos os fluxos: conferir navegação interna e links do painel, recuperação de senha, cadastro, logout, carrinho, checkout, pedido, push e instalação real Android/iOS. Testar duas sessões simultâneas, fechar/reabrir os apps, sair de uma sem perder a outra, negar POST entre origens, conferir cache e links antigos. Rever compartilhamento de cardápio para não divulgar origem de gerenciamento. Antes de ativar, verificar todas as rotas de autenticação e os resultados da suíte completa. Reversão: retirar flag e preservar o domínio original.
