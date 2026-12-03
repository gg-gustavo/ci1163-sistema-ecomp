# Contrato de Operação 10 - gerarRelatorio

Autor: Gabriel Shigueo (GRR20221261)

## Operação
`gerarRelatorio(tipo, filtros)`

## Referências cruzadas
ECU007 - Gerar relatório; DSS: [dss-07-gerar-relatorio.puml](../01-dss/dss-07-gerar-relatorio.puml).

## Pré-condições
- O usuário está autenticado no sistema.
- Existem dados de `Atividade` e `Projeto` cadastrados.
- `tipo` corresponde a `atividades` ou `prestacaoContas`; `filtros` contém critérios válidos para o tipo escolhido.

## Pós-condições
- Uma instância de `Relatorio` foi criada com o `tipo` solicitado, os `filtros` informados e `geradoEm` definido para o momento da geração.
- O conteúdo do `Relatorio` é a integração dos dados de origem (Atividade, RegistroHoras, Projeto e ItemFiscal) filtrados pelo tipo e pelos filtros solicitados, registrada no arquivo PDF gerado; `Relatorio` não mantém associação persistente com as instâncias de origem (snapshot), que não são alteradas.
- O relatório gerado fica disponível para visualização ou download em PDF.

## Anotações
- ECU007 não define fluxos alternativos. O resultado disponibilizado corresponde ao tipo e aos filtros selecionados.
