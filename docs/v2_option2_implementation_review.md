# Review kỹ thuật Phương án 2 – Domain Partitioning trên Global Array

> **Trạng thái:** REVIEW DESIGN – CHƯA PHÊ DUYỆT TRIỂN KHAI / CHƯA ĐỦ ĐIỀU KIỆN MERGE  
> **Phạm vi:** Review độc lập đề xuất Phương án 2 trong `docs/v2_algorithm_review.md`, đối chiếu với V2 hiện tại trong `src/openmp/openmp_sieve.cpp` trên branch `docs/v2-algorithm-review`.  
> **Quyết định kiến trúc:** Chọn Phương án 2 làm hướng phát triển V2 tiếp theo, nhưng phải sửa các điểm MAJOR dưới đây trước khi viết implementation cuối cùng.

---

## 1. Kết luận điều hành

Phương án 2 đảo trục song song hóa từ **marking theo từng base prime** sang **phân hoạch miền chỉ số của global array**. Mỗi task/thread sở hữu một đoạn chỉ số rời nhau, xử lý toàn bộ base prime cần thiết trong đoạn đó, rồi đếm hoặc thu thập prime ngay trên đoạn vừa xử lý.

Đây là hướng đáng chọn vì:

1. Loại bỏ chuỗi worksharing loop/barrier lặp lại theo từng base prime của V2 hiện tại.
2. Tạo quyền sở hữu dữ liệu rõ ràng: mỗi block chỉ có một worker ghi vào.
3. Không cần atomic cho mảng đánh dấu nếu các block thực sự không chồng lấn.
4. Có cơ hội tăng cache locality nhờ xử lý và đếm cùng một miền dữ liệu.
5. Vẫn giữ global-array representation, nên có thể so sánh V1/V2 mà không đổi sang kiến trúc segmented buffer của V3.

Tuy nhiên, bản đề xuất hiện tại **chưa thể đưa thẳng vào code**. Các tuyên bố “0% false sharing”, “tương thích hoàn toàn với schedule/chunk hiện tại” và lựa chọn block tối thiểu 65.536 phần tử chưa đủ cơ sở. Cần sửa cách chọn block, định nghĩa lại chunk, chứng minh phép đánh dấu tại biên miền và tách rõ kết quả CountOnly/CollectPrimes.

**Khuyến nghị:** APPROVED WITH CONDITIONS cho hướng thuật toán; REJECTED cho việc merge implementation nếu chưa xử lý các mục MAJOR trong review này.

---

## 2. Đối chiếu V2 hiện tại

V2 hiện tại sử dụng odd-only global array:

- Chỉ số `i` biểu diễn số lẻ `2*i + 3`.
- Với `N >= 3`, số phần tử là `odd_count = (N - 1) / 2`.
- Mảng đánh dấu là `std::vector<std::uint8_t> is_composite(odd_count, 0)`.
- Danh sách base prime lẻ được sinh đến `floor(sqrt(N))` trong Init Phase.
- Với `num_threads > 1`, V2 mở một parallel region, duyệt từng base prime và thực hiện `omp for schedule(runtime)` hoặc `single` cho từng prime, sau đó mới chạy pha đếm/thu thập.

Do mỗi worksharing construct không dùng `nowait`, V2 có điểm đồng bộ ở cuối từng vòng đánh dấu. Đây là cấu trúc phù hợp để giải thích vì sao số lần đồng bộ tăng theo số base prime. Dù vậy, không nên khẳng định mọi barrier đều đắt hơn phần tính toán theo một hệ số cố định nếu không có phép đo riêng.

Một lưu ý về cách đếm barrier: số lượng chính xác phụ thuộc construct và cấu trúc vùng parallel. Khi viết báo cáo, cần phân biệt **implicit barrier của single/for**, **barrier ở cuối parallel region** và các barrier được loại bỏ do nhánh điều kiện. Không dùng một con số tổng nếu chưa đối chiếu từng construct của phiên bản code được benchmark.

---

## 3. Đặc tả thuật toán Phương án 2 cần thống nhất

### 3.1. Miền chỉ số và ánh xạ số học

Với `N >= 3`:

```text
odd_count = floor((N - 1) / 2)
value(i)  = 2*i + 3
```

Chia miền chỉ số:

```text
[0, odd_count) = [L0, R0) union [L1, R1) ... union [L(B-1), R(B-1))
```

Các điều kiện bắt buộc:

- `L0 = 0`.
- `R(B-1) = odd_count`.
- `Lb < Rb` với mọi block không rỗng.
- `Rb = L(b+1)`.
- Hai block bất kỳ không giao nhau.
- Hợp của các block phải phủ đúng toàn bộ `[0, odd_count)`, không thiếu và không lặp phần tử.
- Block cuối được phép ngắn hơn block khác.

Không nên xây dựng block bằng cách cộng dồn `begin += block_size` mà không kiểm tra overflow. Dùng phép tính có kiểm tra hoặc cách chia quotient/remainder để tạo ranh giới.

### 3.2. Tìm bội lẻ đầu tiên trong block

Với block chỉ số `[begin, end)`, miền số tương ứng là:

```text
low  = 2*begin + 3
high = 2*end + 3       // exclusive
```

Với mỗi base prime lẻ `p), cần tìm bội lẻ nhỏ nhất `first` thỏa mãn:

```text
first >= low
first >= p*p
first % p == 0
first is odd
first < high
```

Một cách diễn đạt an toàn về mặt logic:

1. Tính quotient/remainder của `low / p`.
2. Tìm bội của `p` không nhỏ hơn `low`, kiểm tra overflow trước phép cộng.
3. Nếu bội đó chẵn, cộng thêm `p` để chuyển sang bội lẻ.
4. Lấy giá trị lớn hơn giữa bội lẻ vừa tìm và `p*p`.
5. Nếu `first >= high`, prime `p` không đánh dấu phần tử nào trong block.
6. Nếu có phần tử cần đánh dấu, đổi sang chỉ số:
   `idx = begin + (first - low) / 2`.
7. Đánh dấu:
   `idx += p`.

Giải thích bước nhảy: các bội lẻ liên tiếp của prime lẻ `p) cách nhau `2*p` trong miền số; do mỗi phần tử mảng chỉ đại diện số lẻ và hai giá trị liên tiếp trong mảng cách nhau 2, bước nhảy chỉ số là `p`.

**Không được** dùng `idx += 2*p` trong odd-only array; như vậy sẽ bỏ qua một nửa các bội lẻ cần đánh dấu.

### 3.3. Điều kiện dừng vòng base prime

Trong block `[low, high)`, nếu `p*p >= high`, không có hợp số mới nào bắt đầu từ `p*p) nằm trong block. Vì danh sách base prime tăng dần, có thể dừng vòng lặp.

Điều kiện này phải được viết trên miền số và dùng phép so sánh tránh overflow. Không tính `p*p` trước khi bảo đảm phép nhân nằm trong kiểu số có thể biểu diễn. Có thể dùng phép so sánh tương đương `p > (high - 1) / p` khi các cận đã được kiểm tra phù hợp.

### 3.4. Pseudocode chuẩn hóa

```text
parallel_sieve_v2_domain(N, config):
    handle N < 2
    odd_count = floor((N - 1) / 2)
    base_primes = odd primes <= floor_sqrt(N)
    blocks = partition([0, odd_count), config)

    parallel region:
        parallel-for each block b:
            begin = blocks[b].begin
            end   = blocks[b].end
            low   = 2*begin + 3
            high  = 2*end + 3

            for each odd base prime p in ascending order:
                if p*p >= high:
                    break

                first = first odd multiple of p
                        satisfying first >= max(low, p*p)

                if first < high:
                    idx = begin + (first - low)/2
                    while idx < end:
                        is_composite[idx] = 1
                        idx += p

            scan [begin, end):
                if index is prime:
                    update this block's count/list

    combine block results in ascending block order
    include prime 2 exactly once
```

Pseudocode này là đặc tả logic, chưa phải implementation tối ưu. Phải thống nhất cách xử lý `N < 3`, block rỗng và kiểu dữ liệu trước khi code.

---

## 4. Các vấn đề MAJOR phải sửa

### MAJOR-1: Block size tối thiểu 65.536 có thể làm thiếu parallelism

Đề xuất hiện tại lấy `max(raw_block, 65536)` rồi tính số block. Với N nhỏ hoặc vừa, số block có thể nhỏ hơn số thread. Ví dụ nếu `odd_count` chỉ khoảng 500.000 và block size bị ép lên 65.536, số block chỉ khoảng 8. Với 12 thread, ít nhất 4 thread không có block để xử lý.

Nếu kết hợp Dynamic chunk lớn, số chunk được phân phối còn có thể ít hơn số block, làm giảm số worker thực sự nhận việc.

**Yêu cầu sửa:**

- Không cố định minimum block size theo một hằng số chưa được benchmark.
- Xác định block count trước, từ số thread và mục tiêu oversubscription của task.
- Chỉ sau đó suy ra block boundaries.
- Có ngưỡng chuyển sang tuần tự cho N nhỏ.
- Bảo đảm `B >= T` khi quyết định chạy song song; tốt hơn là thử một số mức `B/T) để benchmark.
- Không mặc định `B = 8T) hoặc `16T) là tối ưu. Đây chỉ có thể là các điểm khảo sát ban đầu.

Đề xuất sweep ban đầu: `B/T ∈ {1, 2, 4, 8, 16}`, loại bỏ cấu hình có block quá nhỏ gây overhead. Kết quả mới quyết định lựa chọn.

### MAJOR-2: Không thể bảo đảm 0% false sharing chỉ bằng căn chỉnh chỉ số theo 64

`std::vector<std::uint8_t>` không cam kết địa chỉ đầu vùng dữ liệu căn chỉnh 64-byte. Nếu base address không aligned, hai block có ranh giới chỉ số là bội số 64 vẫn có thể nằm chung một cache line tại ranh giới.

Ngay cả khi mảng được aligned, phải kiểm tra ranh giới byte thực tế của từng block và cách phân phối block cho thread. False sharing cũng có thể xuất hiện ở metadata hoặc bộ đếm block nếu các thread cập nhật các biến nằm sát nhau.

**Yêu cầu sửa:**

- Nếu muốn tuyên bố không chia sẻ cache line ở mảng đánh dấu, phải bảo đảm aligned allocation (ví dụ custom aligned allocator phù hợp C++17) và ranh giới block được tính từ địa chỉ base đã aligned.
- Nếu không triển khai aligned allocation, chỉ được ghi rằng thiết kế giảm số vùng biên có khả năng false sharing; không được tuyên bố triệt tiêu hoàn toàn.
- Không dùng “cache line luôn là 64 byte” như một bảo đảm của C++ hoặc mọi CPU. Ghi rõ 64-byte là giả định mục tiêu cho nền tảng benchmark; nếu cần tính portable, lấy alignment theo cấu hình nền tảng hoặc không đưa ra cam kết tuyệt đối.
- Phân biệt false sharing với data race: hai thread ghi hai byte khác nhau vẫn có thể data-race-free nhưng gây cache-line ownership traffic.

### MAJOR-3: `v2_mark_chunk_size` không còn cùng ý nghĩa

Trong V2 hiện tại, `v2_mark_chunk_size` được dùng để cấu hình OpenMP runtime và tính `parallel_threshold` cho số bước đánh dấu của một base prime. Trong Phương án 2, vòng lặp song song ngoài cùng chạy trên block. Dùng nguyên giá trị chunk cũ làm số block mỗi lần dispatch là thay đổi ngữ nghĩa cấu hình.

Điều này khiến các benchmark sweep chunk cũ không còn so sánh cùng một đại lượng.

**Yêu cầu sửa:**

- Tách rõ ít nhất ba khái niệm: `block_count` hoặc `block_size`, `schedule_policy`, và `schedule_chunk_blocks`.
- Không âm thầm đổi nghĩa `v2_mark_chunk_size`.
- Nếu cần giữ backward compatibility, giữ tham số cũ cho implementation V2 legacy hoặc tạo config riêng cho V2-domain.
- Cập nhật CLI, parser, metadata JSON, CSV config columns, benchmark runner, analyzer và README đồng bộ.
- Tên cột dữ liệu phải mô tả đúng đại lượng được sweep.

### MAJOR-4: Khẳng định “tương thích hoàn toàn với ma trận sweep hiện tại” là không chính xác

Khi trục song song hóa thay từ vòng lặp đánh dấu theo prime sang vòng lặp block, schedule/chunk điều khiển một loại iteration khác. Vì vậy, số liệu Dynamic/Static và chunk của V2 cũ không thể được coi là cùng điều kiện với V2 mới chỉ vì dùng chung tên tham số.

**Yêu cầu sửa:** tạo một nhóm benchmark V2-domain riêng, ghi rõ block count/size và schedule chunk. Giữ nguyên dữ liệu benchmark cũ, không ghi đè hoặc gộp hai thế hệ kết quả.

### MAJOR-5: Phải chứng minh tính đúng của first multiple tại ranh giới block

Đây là phần dễ gây lỗi logic nhất. Chỉ cần tính sai parity hoặc chỉ số đầu tiên, thuật toán có thể bỏ sót hợp số hoặc đánh dấu nhầm phần tử ngoài block.

**Yêu cầu test tối thiểu:**

- Block bắt đầu trước, tại và sau `p*p`.
- `p*p` nằm đúng tại phần tử đầu block.
- Bội lẻ đầu tiên nằm ngay trước ranh giới block và bội tiếp theo nằm ở đầu block.
- Không có bội của p trong block.
- Block cuối có một phần tử.
- N không phải số lẻ.
- N nhỏ hơn 3.
- N là số chính phương của prime.
- N nằm ngay trước/sau một số chính phương của prime.
- Nằm sát giới hạn kiểu `Prime`/kiểu chỉ số được hỗ trợ.

So sánh toàn bộ danh sách prime với V1, không chỉ so sánh prime count. Count giống nhau không bảo đảm danh sách không sai nếu có một số prime bị bỏ và một hợp số bị thêm.

### MAJOR-6: Loop fusion phải giữ đúng semantics của CountOnly và CollectPrimes

Đếm ngay sau marking trong block là hợp lý vì block đã hoàn tất đánh dấu và không có thread khác ghi vào block đó.

Nhưng cách lưu kết quả phải được thiết kế rõ:

- CountOnly: mỗi block ghi một partial count riêng hoặc dùng reduction phù hợp. Tránh nhiều thread cập nhật cùng một biến không atomic.
- CollectPrimes: mỗi block có vector riêng hoặc vùng output được phân hoạch trước. Không để nhiều thread gọi `push_back` trên cùng một vector.
- Ghép kết quả theo thứ tự block để danh sách prime cuối cùng tăng dần.
- Nếu dùng vector per block, khởi tạo container trước parallel region; mỗi block chỉ được một worker sở hữu tại một thời điểm.
- Tránh cấp phát vector khổng lồ cho mọi block dựa trên ước lượng quá cao. Cần đo allocation overhead và memory peak.

### MAJOR-7: Phải làm rõ load balance theo block

Các block đầu miền số có nhiều bội nhỏ cần đánh dấu hơn block cuối. Vì vậy, block có cùng số phần tử không đồng nghĩa có cùng thời gian xử lý.

Static có thể nhanh hơn Dynamic do giảm dispatch overhead, nhưng không được kết luận Static luôn tối ưu. Cần đo:

- thời gian block min/median/max;
- số block được xử lý bởi mỗi thread;
- mức độ mất cân bằng;
- overhead schedule;
- tổng Compute time.

Nếu instrument thời gian từng block, phải tách benchmark profiling khỏi benchmark hiệu năng chính vì instrumentation có thể làm thay đổi thời gian chạy.

---

## 5. Các vấn đề MINOR / thiết kế cần làm rõ

### MINOR-1: Base prime 2 và số 2

Mảng chỉ chứa số lẻ nên base prime 2 không tham gia marking. Kết quả phải cộng số 2 đúng một lần khi `N >= 2`. Với `N < 2`, kết quả bằng 0. Không để nhánh N nhỏ và nhánh song song cộng số 2 hai lần.

### MINOR-2: Trường hợp block rỗng

Nếu `B > odd_count`, có thể xuất hiện block rỗng. Tốt nhất không sinh block rỗng. Nếu implementation vẫn cho phép, mọi vòng marking và collect phải xử lý an toàn với `begin == end`.

### MINOR-3: Kiểu dữ liệu và overflow

- Dùng kiểu unsigned/signed có chủ đích cho N, index và prime; không trộn signed/unsigned thiếu kiểm soát.
- Kiểm tra `2*begin+3`, `2*end+3`, `p*p`, phép làm tròn lên bội số và `idx += p`.
- Tránh tính `low + p - 1` nếu có thể overflow.
- Không dùng `int` cho tổng số phần tử hoặc số bước khi N có thể vượt giới hạn int.
- Kiểm tra phép ép kiểu khi đưa số lượng block/chunk sang OpenMP integer type.

### MINOR-4: Thread count thực tế

`num_threads(T)` là yêu cầu tạo team, không nên mặc định team thực tế luôn bằng T trong mọi môi trường. Ghi nhận `omp_get_num_threads()` trong vùng parallel và benchmark theo actual team size. Nếu thread limit hoặc runtime policy làm giảm team size, metadata phải phản ánh đúng.

### MINOR-5: Ngưỡng tuần tự

Với N nhỏ, chi phí tạo parallel region và chia block có thể lớn hơn phần marking. Cần xác định crossover threshold từ benchmark. Không lấy một threshold tùy ý rồi tuyên bố tối ưu.

---

## 6. Thiết kế cấu hình và interface đề xuất

Không nên tái sử dụng `v2_mark_chunk_size` cho block scheduling. Có thể dùng cấu hình riêng cho V2-domain:

```cpp
struct V2DomainConfig {
    int num_threads;
    SchedulePolicy schedule;
    std::size_t target_blocks_per_thread;
    std::size_t schedule_chunk_blocks;
    bool collect_primes;
};
```

Đây là interface minh họa; trước khi đưa vào code phải đối chiếu `SieveConfig`, CLI và benchmark schema hiện có. Không nhất thiết phải thêm một struct công khai nếu nhóm muốn mở rộng `SieveConfig`, nhưng semantics phải độc lập.

Các trách nhiệm hàm nên tách rõ:

```cpp
// Tạo partition phủ đúng [0, odd_count), không overlap.
std::vector<BlockRange> make_blocks(...);

// Mark đúng các hợp số trong block được giao.
void mark_block(...);

// Đếm/thu thập prime chỉ trong block đã mark xong.
BlockResult scan_block(...);

// Điều phối OpenMP và ghép kết quả.
SieveResult openmp_sieve_domain(...);
```

Không bắt buộc giữ đúng các tên hàm trên. Mục tiêu là cô lập logic partition, marking và collection để có thể unit-test riêng.

---

## 7. PCAM – đánh giá và yêu cầu hoàn thiện

### 7.1. Partitioning

**Đề xuất:** Phân hoạch miền chỉ số odd-only thành B block liên tục, không giao nhau.

**Điều cần chứng minh:** Phủ kín toàn miền; không overlap; block count đủ lớn để khai thác thread; block size không quá nhỏ gây overhead; có cách xử lý block cuối.

### 7.2. Communication

**Đề xuất:** Base primes là shared read-only. Mỗi worker ghi vùng riêng và kết quả riêng.

**Điều cần chứng minh:** Không có shared mutable state ngoài reduction hoặc vùng kết quả có ownership riêng. Không có atomic trên mảng marking. Nếu dùng metadata per-block, mỗi slot chỉ có một writer.

### 7.3. Agglomeration

**Đề xuất:** Gom toàn bộ thao tác marking và scan/count/collect của một block vào cùng task.

**Lợi ích dự kiến:** Giảm lần quét toàn mảng, tăng temporal locality và giảm đồng bộ.

**Rủi ro:** Block quá lớn làm mất parallelism; block quá nhỏ làm tăng chi phí lặp base prime và quản lý task. Cần benchmark block granularity.

### 7.4. Mapping

**Đề xuất:** OpenMP parallel-for trên block index. Static là baseline đầu tiên; Dynamic/Guided là các biến thể thực nghiệm.

**Điều cần chứng minh:** actual team size, block distribution, load balance và scheduling overhead. Không đồng nhất số block với số thread.

---

## 8. Phân tích độ phức tạp và giới hạn hiệu năng

Gọi:

- `N`: giới hạn sàng.
- `M = pi(sqrt(N)) - 1`: số base prime lẻ.
- `B`: số block.
- `T`: số thread.
- `W(N)`: tổng số thao tác marking của sàng cơ sở.

Tổng công việc marking vẫn xấp xỉ `O(N log log N)`. Tuy nhiên, trong cách chia theo block, mỗi block có thể phải duyệt một phần hoặc toàn bộ danh sách base prime để xác định prime nào có ảnh hưởng đến block. Chi phí kiểm tra metadata theo block có thể lên tới `O(B*M)), tùy cách dừng vòng prime và cách tính first multiple.

Do đó, không nên chỉ viết complexity `O(N log log N + B*M)` mà không giải thích đây là overhead kiểm tra/khởi tạo; cũng không nên bỏ qua nó trong benchmark nhỏ.

Mô hình thời gian khái quát:

```text
T_total ≈ T_init
        + T_mark_work / effective_parallelism
        + T_base_prime_checks
        + T_schedule
        + T_scan_collect
        + T_merge
```

Đây là mô hình phân tích, không phải công thức dự đoán số đo. Với N nhỏ, `T_schedule + T_base_prime_checks` có thể chiếm tỷ trọng lớn. Với N lớn, marking và truy cập bộ nhớ có thể chi phối. Cần dùng số liệu thật để xác định vùng hoạt động.

---

## 9. Benchmark plan – bắt buộc trước merge

### 9.1. Giữ baseline và dữ liệu cũ

Không ghi đè bất kỳ CSV/JSON/log/biểu đồ nào của V2 cũ. Tạo tên run riêng, ví dụ:

```text
v2_domain_<date>_<config>.csv
v2_domain_<date>_<config>.metadata.json
v2_domain_<date>_<config>.log
```

Metadata phải ghi commit SHA chứa implementation được benchmark, branch, compiler/version/flags, CPU, RAM, OS, OpenMP runtime, actual thread count, N, repeat, schedule, block config và output mode.

### 9.2. Ma trận thí nghiệm tối thiểu

- N: `10^6`, `10^7`, `10^8` (giữ tương thích baseline cũ).
- Threads: `1, 2, 4, 8, 12` nếu máy hỗ trợ.
- Blocks per thread: `1, 2, 4, 8, 16` làm điểm khảo sát ban đầu.
- Schedule: Static, Dynamic; Guided có thể là mở rộng nếu runtime/API hỗ trợ đúng.
- Dynamic chunk: ít nhất `1, 2, 4, 8` block để đo ảnh hưởng dispatch; không đồng nhất với chunk cũ.
- Output mode: CountOnly và CollectPrimes phải có test correctness; benchmark đầy đủ có thể tách vì CollectPrimes chịu thêm allocation/merge.
- Repeats: tối thiểu 15 cho mỗi cấu hình chính; đề bài yêu cầu ít nhất 5.
- Timing: Init, Compute, I/O tách riêng. Không đưa thời gian phân tích CSV/vẽ biểu đồ vào Compute.

Báo cáo Median, Min-Max và IQR hoặc Std. Không chỉ báo cáo lần chạy nhanh nhất.

### 9.3. Các cặp so sánh cần có

1. V1 tuần tự vs V2 hiện tại (legacy).
2. V1 tuần tự vs V2-domain.
3. V2 legacy vs V2-domain.
4. V2-domain Static vs Dynamic.
5. V2-domain theo thread count.
6. V2-domain theo block granularity.

Speedup chỉ dùng cho cặp sequential-to-parallel có cùng workload và semantics. Không gọi tỷ số giữa hai biến thể song song là parallel speedup; gọi là relative runtime hoặc performance ratio.

### 9.4. Kiểm soát điều kiện đo

- Dùng cùng máy, cùng compiler, cùng build type và cùng N.
- Không chạy đồng thời các workload nền nặng.
- Ghi rõ CPU model, physical/logical cores, RAM, OS, compiler, OpenMP runtime.
- Dùng warm-up thống nhất.
- Không thay đổi CPU power plan giữa các batch nếu không ghi nhận.
- Không trộn số liệu từ Apple M5 với số liệu GCC/MSYS2 trên máy khác thành một bảng so sánh trực tiếp.
- Nếu kết quả bất thường, chạy lại batch và giữ cả dữ liệu cũ lẫn mới; không xóa outlier chỉ vì không thuận lợi.

---

## 10. Bộ test correctness và safety gate

### 10.1. Test toán học

- `N = 0, 1, 2, 3, 4`.
- `N = 8, 9, 24, 25, 48, 49`.
- Các giá trị quanh bình phương prime: `p*p - 1`, `p*p`, `p*p + 1`.
- Các giá trị quanh ranh giới block.
- N chẵn và N lẻ.
- Block cuối ngắn.
- Số block bằng 1, bằng T, lớn hơn T và lớn hơn nhiều lần T.
- `num_threads = 1` và nhiều thread.
- CountOnly và CollectPrimes.
- Static và Dynamic.

### 10.2. Oracle

Với mọi test:

1. So sánh count V2-domain với V1.
2. Khi CollectPrimes, so sánh toàn bộ vector prime với V1.
3. Kiểm tra vector tăng nghiêm ngặt.
4. Kiểm tra không trùng lặp.
5. Kiểm tra mọi phần tử trong vector là prime bằng oracle phù hợp cho bộ test nhỏ.
6. Kiểm tra count bằng vector size.

### 10.3. Concurrency và memory

- Xác nhận mỗi index thuộc đúng một block.
- Xác nhận mỗi block chỉ có một writer trong một thời điểm.
- Không dùng `std::vector<bool>` cho mảng đánh dấu.
- Không dùng `nowait` để cho phép worker scan block trước khi marking block đó hoàn tất.
- Không truy cập vector block result từ nhiều worker nếu ownership không được bảo đảm.
- Chạy sanitizer phù hợp toolchain; ghi rõ sanitizer nào đã chạy và giới hạn tương thích OpenMP.
- Kiểm tra allocation failure và exception policy. Không ném exception thoát khỏi OpenMP worker mà không có cơ chế xử lý phù hợp.

---

## 11. Tiêu chí nghiệm thu PR và quyết định merge

### BLOCKER

- Có sai kết quả ở bất kỳ test correctness nào.
- Có block overlap hoặc bỏ sót index.
- Có data race, out-of-bounds hoặc integer overflow có thể xảy ra với miền N được hỗ trợ.
- CollectPrimes không tăng dần hoặc khác V1.
- Benchmark ghi đè dữ liệu cũ hoặc metadata không xác định được commit được đo.

### MAJOR

- Số block không đủ khai thác thread trong cấu hình dự kiến.
- Dùng lại `v2_mark_chunk_size` với semantics mới mà không đổi schema.
- Tuyên bố loại bỏ false sharing nhưng không bảo đảm alignment.
- Không có benchmark đối chiếu V2 legacy và V2-domain.
- Không tách Init/Compute/I/O.
- Không có benchmark nhiều N, nhiều thread và đủ repeats.
- Không cập nhật CLI, metadata, analyzer và docs theo cấu hình mới.

### MINOR

- Tên biến/config chưa mô tả đúng semantics.
- Tài liệu chưa giải thích điều kiện dừng theo `p*p`.
- Thiếu test cho một số trường hợp biên không ảnh hưởng đường chạy phổ biến nhưng vẫn thuộc miền hỗ trợ.

### APPROVED gate

Chỉ xem xét merge khi:

- [ ] Đặc tả partition và marking được hoàn thiện.
- [ ] Interface/config được thống nhất.
- [ ] Unit tests cho partition và first-multiple pass.
- [ ] V1/V2-domain khớp cả count và full prime list.
- [ ] Debug và Release CTest pass.
- [ ] Safety checks đã chạy và kết quả được ghi trung thực.
- [ ] Benchmark V2 legacy vs V2-domain có dữ liệu đầy đủ.
- [ ] Hiệu năng không suy giảm nghiêm trọng ở N nhỏ và có cải thiện có ý nghĩa ở N lớn hoặc có giải thích rõ trade-off.
- [ ] README, docs, metadata schema và AI_USAGE được cập nhật.
- [ ] Có cross-review từ thành viên không trực tiếp viết implementation.

---

## 12. Phân công đề xuất

| Vai trò | Trách nhiệm | Deliverable |
|---|---|---|
| Thành viên 1 – tác giả thuật toán | Chỉnh đặc tả Phương án 2, xử lý các MAJOR-1 đến MAJOR-6, triển khai partition/mark/scan | `src/openmp/openmp_sieve.cpp` hoặc module V2-domain tách riêng; unit tests; cập nhật `docs/v2_algorithm_review.md` |
| Thành viên 2 – performance reviewer | Thiết kế sweep block granularity/schedule/thread, kiểm tra metadata và phân tích load balance | Benchmark scripts/config, CSV/JSON/log mới, báo cáo V2 legacy vs V2-domain |
| Nhóm trưởng – integration owner | Duyệt interface, review correctness, kiểm tra PCAM, benchmark reproducibility và quyết định merge | Cross-review, CI/test evidence, README và merge checklist |

Không để hai thành viên cùng sửa implementation file trong cùng thời điểm. Thành viên 2 review độc lập trên PR của thành viên 1; mọi thay đổi interface phải được thống nhất trước khi merge.

---

## 13. Phán quyết review

**Hướng kiến trúc:** APPROVED WITH CONDITIONS.  
**Bản đề xuất hiện tại để triển khai nguyên trạng:** REJECTED.  
**Merge vào main:** NOT APPROVED – chưa có implementation, test và benchmark chứng minh.

Phương án 2 là hướng phù hợp để phát triển V2 tiếp theo. Nhưng giá trị của nó không nằm ở tuyên bố “ít barrier hơn” đơn thuần; implementation phải đồng thời giải quyết đúng partition, first odd multiple, block granularity, memory alignment, load balance và semantics của benchmark.

Ưu tiên thứ tự triển khai:

1. Chốt đặc tả chỉ số và first odd multiple.
2. Viết unit test cho partition và marking độc lập.
3. Chốt config mới, không tái sử dụng sai nghĩa chunk cũ.
4. Implement CountOnly trước, sau đó CollectPrimes.
5. Chạy correctness Debug/Release.
6. Benchmark V2 legacy vs V2-domain.
7. Chỉ sau đó mới quyết định merge.

> Review này là đánh giá thiết kế dựa trên tài liệu và mã nguồn được đọc trên branch tại thời điểm review. Chưa có implementation Phương án 2 được chạy, vì vậy không đưa ra kết luận hiệu năng hoặc xác nhận runtime correctness.
