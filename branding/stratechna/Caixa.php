<?php
// Stratechna Events (30-11-2026): entrar com a palavra-passe da caixa de correio.
//
// Regra do Vítor (30-11): todas as apps do Orbit herdam as credenciais estabelecidas uma única vez — a da
// caixa. Igual ao Docs, ao Chat e ao Sign: quando a palavra-passe do Events não serve, confirma-se no IMAP do
// BDS (IP público, certificado fixado pelo nome StratechnaHostingBDS — o stratechna-apps não está na rede
// privada) ou, se o domínio tem o correio num fornecedor conhecido (Zoho, iCloud, Fastmail — pelo MX), no
// IMAP desse fornecedor; se a caixa a aceitar, grava-se no Events e o login segue como sempre.
// Chamado no início do LoginService::authenticate (passo 2 do Dockerfile). A imagem não tem a extensão imap
// do PHP: fala-se IMAP directamente (saudação, LOGIN, LOGOUT).
// Só para contas que JÁ existem (nunca cria contas). No máximo 5 confirmações no correio por pessoa a cada
// 10 minutos. Desliga-se com EVENTS_ENTRADA_CAIXA=0.

namespace HiEvents\Stratechna;

use HiEvents\Models\User;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Log;

final class Caixa
{
    private const FORNECEDORES = [
        [['zoho.eu'], ['imap.zoho.eu', 993]], [['zoho.com'], ['imap.zoho.com', 993]], [['zoho.in'], ['imap.zoho.in', 993]],
        [['icloud.com', 'me.com'], ['imap.mail.me.com', 993]], [['messagingengine.com'], ['imap.fastmail.com', 993]],
    ];

    public static function preparar(string $email, string $password): void
    {
        try {
            if (getenv('EVENTS_ENTRADA_CAIXA') === '0') {
                return;
            }
            $email = strtolower(trim($email));
            if (!str_contains($email, '@') || $password === '' || strlen($password) > 128) {
                return;
            }
            $u = User::query()->whereRaw('lower(email) = ?', [$email])->first();
            if ($u === null || Hash::check($password, (string)$u->password)) {
                return;
            }
            $chave = 'stratechna_caixa:tentativas:' . $u->id;
            $n = (int)Cache::get($chave, 0);
            if ($n >= 5) {
                return;
            }
            Cache::put($chave, $n + 1, 600);
            if (!self::caixaAceita($email, $password)) {
                return;
            }
            $u->password = Hash::make($password);
            $u->save();
            Cache::forget($chave);
            Log::info('stratechna_caixa: palavra-passe do Events gravada a partir da caixa (utilizador ' . $u->id . ')');
        } catch (\Throwable $e) {
            Log::warning('stratechna_caixa: falhou (' . get_class($e) . ')');
        }
    }

    public static function caixaAceita(string $email, string $pwd): bool
    {
        $bds = ['ssl' => ['peer_name' => 'StratechnaHostingBDS', 'verify_peer' => true, 'verify_peer_name' => true,
                          'cafile' => __DIR__ . '/bds-mail.crt']];
        $ip = getenv('EVENTS_ENTRADA_CAIXA_HOST') ?: '49.13.85.31';
        if (self::imap($ip, 993, $bds, $email, $pwd)) {
            return true;
        }
        $fora = self::imapDeFora($email);
        return $fora !== null && self::imap($fora[0], $fora[1], ['ssl' => ['verify_peer' => true, 'verify_peer_name' => true]], $email, $pwd);
    }

    private static function imapDeFora(string $email): ?array
    {
        $dominio = substr(strrchr($email, '@'), 1);
        $mx = Cache::remember('stratechna_caixa:mx:' . $dominio, 86400, function () use ($dominio) {
            $r = @dns_get_record($dominio, DNS_MX) ?: [];
            return array_map(fn($x) => strtolower(rtrim($x['target'] ?? '', '.')), $r);
        });
        foreach (self::FORNECEDORES as [$sufixos, $imap]) {
            foreach ($mx as $h) {
                foreach ($sufixos as $s) {
                    if ($h === $s || str_ends_with($h, '.' . $s)) {
                        return $imap;
                    }
                }
            }
        }
        return null;
    }

    private static function citar(string $s): string
    {
        return '"' . str_replace(['\\', '"'], ['\\\\', '\\"'], $s) . '"';
    }

    private static function imap(string $host, int $porta, array $ctx, string $email, string $pwd): bool
    {
        if (preg_match('/[\r\n\0]/', $email . $pwd)) {
            return false;
        }
        $s = @stream_socket_client("tls://$host:$porta", $errno, $erro, 10, STREAM_CLIENT_CONNECT, stream_context_create($ctx));
        if (!$s) {
            Log::warning('stratechna_caixa: IMAP indisponível (' . $host . ')');
            return false;
        }
        stream_set_timeout($s, 10);
        try {
            $l = fgets($s);
            if ($l === false || !str_starts_with($l, '* OK')) {
                return false;
            }
            fwrite($s, 'a1 LOGIN ' . self::citar($email) . ' ' . self::citar($pwd) . "\r\n");
            while (($l = fgets($s)) !== false) {
                if (str_starts_with($l, 'a1 ')) {
                    $ok = str_starts_with($l, 'a1 OK');
                    fwrite($s, "a2 LOGOUT\r\n");
                    return $ok;
                }
            }
            return false;
        } finally {
            fclose($s);
        }
    }
}
