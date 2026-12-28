package cn.dandelion.flipclock;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.List;

/**
 * 极简 SNTP / NTP v3/v4 客户端（RFC 4330 / RFC 5905 客户端模式）。
 * 纯 Java 实现，不依赖 Google Play 服务，也不使用 Android 隐藏 API。
 * 可在桌面 JVM 直接单元测试。
 */
public final class NtpClient {
    private static final long NTP_EPOCH_OFFSET_SEC = 2208988800L; // 1900 -> 1970 秒差
    private static final long MAX_FRACTION = 4294967296L;        // 2^32

    public static final class Sample {
        public final long offsetMs;   // 服务器 UTC 毫秒 - 本地 UTC 毫秒
        public final long delayMs;    // 往返延迟扣除服务器处理时间
        public final long t4;         // 本地收到响应的 UTC 毫秒

        Sample(long offsetMs, long delayMs, long t4) {
            this.offsetMs = offsetMs;
            this.delayMs = delayMs;
            this.t4 = t4;
        }
    }

    public static final class SyncResult {
        public boolean ok;
        public long offsetMs;
        public long delayMs;
        public String server;
        public int port;
        public String error;          // 面向用户的中文失败原因（成功时为 null）

        public String summary() {
            if (ok) {
                return "同步成功 · 偏差 " + formatOffset(offsetMs) + " ms · 延迟 " + delayMs + " ms";
            }
            return error == null ? "同步失败" : error;
        }
    }

    private NtpClient() {
    }

    public static String formatOffset(long ms) {
        return (ms >= 0 ? "+" : "") + ms;
    }

    /**
     * 校验服务器地址合法性：去空格、限制长度、只允许域名/IP 字符，拒绝 file://、斜杠路径等。
     */
    public static String sanitizeHost(String raw) throws IllegalArgumentException {
        if (raw == null) throw new IllegalArgumentException("服务器地址不能为空");
        String h = raw.trim();
        if (h.length() == 0) throw new IllegalArgumentException("服务器地址不能为空");
        if (h.length() > 100) throw new IllegalArgumentException("服务器地址过长（最多 100 字符）");
        for (int i = 0; i < h.length(); i++) {
            char c = h.charAt(i);
            boolean ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
                    || (c >= '0' && c <= '9') || c == '.' || c == '-' || c == '_' || c == ':' || c == '%';
            if (!ok) {
                throw new IllegalArgumentException("服务器地址含有非法字符（请只填域名或 IP）");
            }
        }
        return h;
    }

    /**
     * 执行一次完整同步：解析域名全部 IP，最多采样 maxSamples 个有效样本，取 delay 最小的一次。
     * 所有失败都会汇总成明确原因返回，不抛异常给调用方。
     */
    public static SyncResult sync(String hostRaw, int port, int timeoutMs, int maxSamples) {
        SyncResult res = new SyncResult();
        String host;
        try {
            host = sanitizeHost(hostRaw);
        } catch (IllegalArgumentException e) {
            res.ok = false;
            res.error = e.getMessage();
            return res;
        }
        if (port < 1 || port > 65535) {
            res.ok = false;
            res.error = "端口号无效（应为 1–65535）";
            return res;
        }
        if (timeoutMs < 1000) timeoutMs = 1000;
        if (timeoutMs > 8000) timeoutMs = 8000;
        if (maxSamples < 1) maxSamples = 1;
        if (maxSamples > 4) maxSamples = 4;

        InetAddress[] addrs = null;
        Throwable dnsErr = null;
        for (int dnsTry = 0; dnsTry < 3; dnsTry++) {
            try {
                addrs = InetAddress.getAllByName(host);
                dnsErr = null;
                if (addrs != null && addrs.length > 0) break;
            } catch (UnknownHostException e) {
                dnsErr = e;
            } catch (Throwable t) {
                dnsErr = t;
                break; // 非 UnknownHost 异常不盲目重试
            }
            if (dnsTry < 2) {
                try { Thread.sleep(400L); } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }
        if (dnsErr != null || addrs == null || addrs.length == 0) {
            res.ok = false;
            if (dnsErr instanceof UnknownHostException) {
                res.error = "域名解析失败，请检查服务器地址或网络连接";
            } else if (dnsErr != null) {
                res.error = "域名解析异常：" + safeMsg(dnsErr);
            } else {
                res.error = "域名未解析到可用 IP 地址";
            }
            return res;
        }
        if (addrs == null || addrs.length == 0) {
            res.ok = false;
            res.error = "域名未解析到可用 IP 地址";
            return res;
        }

        // 策略：轮询解析出的 IP，找到第一个能正常应答的 IP 后，就针对该 IP 补采到 maxSamples 次取最小延迟；
        // 避免在不响应的 IP 上反复等待超时（如部分域名多 A 记录中仅有部分可用）。
        List<Sample> samples = new ArrayList<Sample>();
        String lastNetError = null;
        boolean anyTimeout = false;
        int perTryTimeout = Math.min(timeoutMs, 2500);
        List<InetAddress> failedAddrs = new ArrayList<InetAddress>();
        InetAddress workingAddr = null;

        for (int round = 0; round < 2 && workingAddr == null; round++) {
            for (int i = 0; i < addrs.length && workingAddr == null; i++) {
                InetAddress addr = addrs[i];
                if (round == 0 && failedAddrs.contains(addr)) continue;
                try {
                    Sample s = queryOnce(addr, port, perTryTimeout);
                    if (s != null && s.delayMs >= 0 && s.delayMs < 3000) {
                        workingAddr = addr;
                        samples.add(s);
                        break;
                    }
                } catch (SocketTimeoutException e) {
                    anyTimeout = true;
                } catch (Throwable t) {
                    lastNetError = safeMsg(t);
                }
                if (round == 0) failedAddrs.add(addr);
            }
        }

        if (workingAddr != null) {
            for (int k = samples.size(); k < maxSamples; k++) {
                try {
                    Sample s = queryOnce(workingAddr, port, 2000);
                    if (s != null && s.delayMs >= 0 && s.delayMs < 3000) {
                        samples.add(s);
                    }
                } catch (Throwable ignore) {
                    // 已有一个有效样本，补采失败不影响结果
                }
                try { Thread.sleep(40L); } catch (InterruptedException ie) { break; }
            }
        }

        if (samples.isEmpty()) {
            res.ok = false;
            if (lastNetError != null && !anyTimeout) {
                res.error = "网络连接失败：" + lastNetError;
            } else {
                res.error = "请求超时无响应（请检查网络、防火墙或 UDP " + port + " 是否被阻断）";
            }
            return res;
        }

        Sample best = samples.get(0);
        for (int i = 1; i < samples.size(); i++) {
            Sample s = samples.get(i);
            if (s.delayMs < best.delayMs) best = s;
        }
        res.ok = true;
        res.offsetMs = best.offsetMs;
        res.delayMs = best.delayMs;
        res.server = host;
        res.port = port;
        return res;
    }

    private static Sample queryOnce(InetAddress addr, int port, int timeoutMs) throws IOException {
        byte[] req = new byte[48];
        // LI=0, VN=4, Mode=3 (client) -> 0x23
        req[0] = 0x23;
        // 其余字段保持 0；Transmit Timestamp 填入请求时刻 t1（NTP 格式）
        long t1 = System.currentTimeMillis();
        writeNtpTimestamp(req, 40, t1);

        DatagramSocket sock = null;
        try {
            sock = new DatagramSocket();
            sock.setSoTimeout(timeoutMs);
            DatagramPacket send = new DatagramPacket(req, req.length, addr, port);
            sock.send(send);

            byte[] buf = new byte[1024];
            DatagramPacket recv = new DatagramPacket(buf, buf.length);
            sock.receive(recv);
            long t4 = System.currentTimeMillis();

            int n = recv.getLength();
            if (n < 48) {
                throw new IOException("响应包长度不足（" + n + " 字节）");
            }
            int b0 = buf[0] & 0xff;
            int li = (b0 >> 6) & 0x3;
            int vn = (b0 >> 3) & 0x7;
            int mode = b0 & 0x7;
            int stratum = buf[1] & 0xff;

            if (li == 3) {
                throw new IOException("服务器返回未同步告警（LI=3）");
            }
            if (mode != 4 && mode != 5) {
                throw new IOException("非服务器响应包（Mode=" + mode + "）");
            }
            if (stratum == 0 || stratum >= 16 || stratum == 255) {
                throw new IOException("服务器层级不可用（Stratum=" + stratum + "）");
            }
            if (vn < 3 || vn > 4) {
                throw new IOException("不支持的 NTP 版本（VN=" + vn + "）");
            }

            // Originate Timestamp (t1) 应与请求中的 Transmit Timestamp 一致（防错包/重放旧响应）
            long origNtp = readNtpFixed64(buf, 24);
            long reqNtp = readNtpFixed64(req, 40);
            // 容许末 32 位小数轻微差异（个别服务器/网络设备做精度截断），但秒字段必须相同
            if ((origNtp >>> 32) != (reqNtp >>> 32)) {
                throw new IOException("响应 Originate 时间戳与请求不匹配");
            }

            long t2 = ntpToUnixMs(readNtpFixed64(buf, 32));
            long t3 = ntpToUnixMs(readNtpFixed64(buf, 40));
            long delay = (t4 - t1) - (t3 - t2);
            long offset = ((t2 - t1) + (t3 - t4)) / 2L;
            return new Sample(offset, delay, t4);
        } finally {
            if (sock != null) {
                try {
                    sock.close();
                } catch (Throwable ignore) {
                }
            }
        }
    }

    private static void writeNtpTimestamp(byte[] buf, int offset, long unixMs) {
        long sec1900 = (unixMs / 1000L) + NTP_EPOCH_OFFSET_SEC;
        long msInSec = unixMs % 1000L;
        if (msInSec < 0) msInSec += 1000L;
        long frac = (msInSec * MAX_FRACTION) / 1000L;
        long val = ((sec1900 & 0xffffffffL) << 32) | (frac & 0xffffffffL);
        for (int i = 0; i < 8; i++) {
            buf[offset + i] = (byte) ((val >>> (56 - 8 * i)) & 0xff);
        }
    }

    private static long readNtpFixed64(byte[] buf, int offset) {
        long v = 0L;
        for (int i = 0; i < 8; i++) {
            v = (v << 8) | (buf[offset + i] & 0xffL);
        }
        return v; // Java long 64 位完整保留
    }

    private static long ntpToUnixMs(long fixed64) {
        long sec = (fixed64 >>> 32) & 0xffffffffL;
        long frac = fixed64 & 0xffffffffL;
        long unixSec = sec - NTP_EPOCH_OFFSET_SEC;
        return unixSec * 1000L + (frac * 1000L) / MAX_FRACTION;
    }

    private static String safeMsg(Throwable t) {
        String m = t.getMessage();
        return (m == null || m.length() == 0) ? t.getClass().getSimpleName() : m;
    }
}
