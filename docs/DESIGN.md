# ShardRelay：复刻范围、优化与可复跑证据

## 为什么选它

搜索比较了三条有公开参考的路径：[Backblaze JavaReedSolomon](https://github.com/Backblaze/JavaReedSolomon) 的擦除恢复、[GNU Radio Channel Model](https://wiki.gnuradio.org/index.php/Channel_Model) 的 AWGN/采样与频偏仿真，以及 [liquid-dsp](https://liquidsdr.org/) 的分帧与纠错。后两个方向和已有的 AirLink/LinkBridge 更接近；擦除恢复考察的是更上层的包级可靠传输，能研究如何在不增加冗余时抵抗连续丢包。

## 复刻与出处

上游：Backblaze, Inc., [JavaReedSolomon](https://github.com/Backblaze/JavaReedSolomon)，[MIT 许可](https://github.com/Backblaze/JavaReedSolomon/blob/d3c481dc69471e0c47ff6f67f33d53bde941675e/LICENSE)。未再分发上游代码。本库只承诺测试过的码行为：GF(256)、模多项式 0x11D、按整数 0…n−1 取范德蒙行、乘上前 k 行的逆，使数据行成为单位阵。上游示例文件格式、Java API、并行化、全部参数范围和速度均未声称兼容。

```sh
git clone https://github.com/Backblaze/JavaReedSolomon.git build/upstream
git -C build/upstream checkout d3c481dc69471e0c47ff6f67f33d53bde941675e
python tools/upstream_check.py build/upstream build/java-check.json
```

比较脚本编译并执行上游未改的 Java 源码，只用自己写的桥接程序读写测试数据。6 种分片布局、每种 12 组，每组移除恰好 m 张分片且至少包含一张数据片；两套程序的校验片及恢复后的数据全部逐字节相同。详见 `evidence/upstream.json`。项目自己写的核心实现使用有限域查表、向量化异或和受限的反矩阵缓存；未人为构造 Java 性能对比。

## 自己新增的传输层实验

同一份约 96 KiB 文件，24 块、每块 8×512 字节数据 + 4×512 字节冗余。每记录另有 21 字节固定头及 CRC；两种发送顺序开销完全相同。块内恢复最多 4 个已知擦除。对输入包校验长度、对象标签、分片索引和 CRC；校验失败当擦除。按块/分片 ID 重组，校验整文件 SHA-256 后才落盘。不能防恶意改包，也不替代认证与加密。

顺序发送先发完一个块再发下一个；宽度 W 的交织将每组 W 个块轮流发同一个分片索引。均匀独立丢包和突发丢包的配对实验使用相同的**发送位置**掩码，而非相同分片 ID。每组 96 次：

| 合成信道 | 顺序 | 两块交织 | 四块交织 |
|---|---:|---:|---:|
| 独立丢包 p=8% | 93/96 | 92/96 | 94/96 |
| 一段连续 8 包 | 9/96 | 96/96 | 96/96 |
| 两段各连续 8 包（允许重叠） | 0/96 | 90/96 | 96/96 |
| 一段连续 20 包 | 0/96 | 0/96 | 29/96 |

连续段对齐到不同组边界时结果不同；长度 20 已超过四块同组的 16 个总冗余预算，不能保证恢复。独立随机丢包下顺序不改变分布，93 与 94 的差异不证明交织普遍有益。真正在线系统需承担窗口等待、缓存、包排序和超时；当前实现离线处理有界文件，没有发网络流量或测量线上时延。

## 简历写法

可标注「**Backblaze Reed–Solomon 编解码复刻 / Python 独立实现**」，然后把自己的扩展明确写成「设计跨块交织和完整性检查；同一带宽预算下，单段 8 包突发丢失的合成测试中将文件恢复从 9/96 提至 96/96」。按自己实际复跑、阅读和修改过的部分描述，不把已有算法写成发明，也不把仿真说成实网。
