/*
 * vibmon: the fan monitor that runs on the board.
 *
 *     vibmon [-m model.onnx] [-c ae.json] [-f recording.bin] [-n windows]
 *            [-w hold_seconds] [-a windows] [-v] [-F]
 *
 * Reads accel X, Y, Z from the BMI160's hardware FIFO at 1600 Hz (set up as
 * tools/record.sh does), or from a recording made by record.sh (-f), and
 * every 5 s window prints a verdict:
 *
 *   fan off   no rotation line: the strongest PSD bin in 40-60 Hz is less
 *             than 30 times the median of that band (as tools/detect.py).
 *   waiting   the fan was switched on, or the program started, less than
 *             hold_seconds ago (default 180; -w 0 for none): spin-up looks
 *             like a fault to the model (LOG.md P25). With -f the recording
 *             is taken to start settled, so only a switch-on in it holds.
 *   normal / FAULT
 *             the autoencoder's score against the threshold in ae.json,
 *             for this window alone.
 *
 * ALARM in the next column once that many windows in a row (-a, default 3)
 * are FAULT: the faults flag every window, normal running gives the odd
 * single flagged window (LOG.md P33). -v adds the 16 model inputs to each
 * line.
 *
 * Next to it, the rotation-peak baseline: the strongest PSD bin in 40-60 Hz
 * against its own threshold in ae.json.
 *
 * The model's input is computed as in tools/train.py: Welch PSD (1024-point
 * Hann, 50% overlap, each segment's mean removed, one-sided, (m/s^2)^2/Hz,
 * x+y+z), the median PSD bin within each of 16 bands over 5-809 Hz, log10.
 * The ONNX model takes those 16 numbers and returns the score.
 *
 * -F prints the 16 features and the rotation peak instead of judging, for
 * checking against the Python code. Built with -DNO_ORT the program has no
 * model (score printed as nan), for that check on a PC.
 */
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

#ifndef NO_ORT
#include <onnxruntime/onnxruntime_c_api.h>
#endif

#define NFFT 1024
#define NBIN (NFFT / 2 + 1)
#define BANDS 16
#define RUN_RATIO 30.0          /* tools/detect.py */
#define IIO "/sys/bus/iio/devices/iio:device0"
#define DEV "/dev/iio:device0"

static double fs, window_s, threshold, scale, rot_lo, rot_hi, rot_thr;
static double edges[BANDS + 1];

static volatile sig_atomic_t stop;

static void on_signal(int sig)
{
	(void)sig;
	stop = 1;
}

static void die(const char *msg)
{
	fprintf(stderr, "vibmon: %s\n", msg);
	exit(1);
}

static double now(void)
{
	struct timespec t;

	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec * 1e-9;
}

/* ---- settings from ae.json (written by tools/train.py) ---- */

static char *read_file(const char *path)
{
	FILE *f = fopen(path, "r");
	char *s;
	long n;

	if (!f)
		return NULL;
	fseek(f, 0, SEEK_END);
	n = ftell(f);
	rewind(f);
	s = malloc(n + 1);
	if (!s || fread(s, 1, n, f) != (size_t)n)
		die("cannot read settings file");
	s[n] = 0;
	fclose(f);
	return s;
}

/* The value after "key": as numbers; a list gives up to max of them. */
static int json_nums(const char *js, const char *key, double *out, int max)
{
	char pat[64];
	const char *p;
	char *end;
	int n = 0;

	snprintf(pat, sizeof(pat), "\"%s\"", key);
	p = strstr(js, pat);
	if (!p)
		return 0;
	p = strchr(p + strlen(pat), ':');
	if (!p)
		return 0;
	p++;
	while (*p == ' ' || *p == '\n' || *p == '\t' || *p == '\r')
		p++;
	if (*p != '[') {
		out[0] = strtod(p, &end);
		return end != p;
	}
	p++;
	while (n < max) {
		double v = strtod(p, &end);

		if (end == p)
			break;
		out[n++] = v;
		p = end;
		while (*p == ',' || *p == ' ' || *p == '\n' || *p == '\t' ||
		       *p == '\r')
			p++;
	}
	return n;
}

static void need(const char *js, const char *key, double *out, int n)
{
	if (json_nums(js, key, out, n) != n) {
		fprintf(stderr, "vibmon: settings: %s missing or not %d number(s)\n",
			key, n);
		exit(1);
	}
}

static void load_settings(const char *path)
{
	char *js = read_file(path);
	double v, r[2];

	if (!js) {
		fprintf(stderr, "vibmon: cannot open %s\n", path);
		exit(1);
	}
	need(js, "threshold", &threshold, 1);
	need(js, "fs_hz", &fs, 1);
	need(js, "window_s", &window_s, 1);
	need(js, "accel_scale_m_s2", &scale, 1);
	need(js, "rotation_peak_threshold", &rot_thr, 1);
	need(js, "band_edges_hz", edges, BANDS + 1);
	need(js, "rotation_band_hz", r, 2);
	rot_lo = r[0];
	rot_hi = r[1];
	need(js, "nfft", &v, 1);
	if (v != NFFT)
		die("settings: nfft is not 1024");
	need(js, "overlap", &v, 1);
	if (v != 0.5)
		die("settings: overlap is not 0.5");
	free(js);
}

/* ---- features ---- */

static double hann[NFFT], cosv[NFFT / 2], sinv[NFFT / 2], hann_norm;
static int bitrev[NFFT];

static void fft_init(void)
{
	double w2 = 0;
	int i, b;

	/* numpy.hanning: symmetric, zero at both ends. */
	for (i = 0; i < NFFT; i++) {
		hann[i] = 0.5 - 0.5 * cos(2 * M_PI * i / (NFFT - 1));
		w2 += hann[i] * hann[i];
	}
	hann_norm = fs * w2;
	for (i = 0; i < NFFT / 2; i++) {
		cosv[i] = cos(2 * M_PI * i / NFFT);
		sinv[i] = -sin(2 * M_PI * i / NFFT);
	}
	for (i = 0; i < NFFT; i++) {
		int r = 0;

		for (b = 1; b < NFFT; b <<= 1)
			r = (r << 1) | !!(i & b);
		bitrev[i] = r;
	}
}

/* In place, radix 2. */
static void fft(double *re, double *im)
{
	int i, len, k;

	for (i = 0; i < NFFT; i++)
		if (i < bitrev[i]) {
			double t = re[i];

			re[i] = re[bitrev[i]];
			re[bitrev[i]] = t;
			t = im[i];
			im[i] = im[bitrev[i]];
			im[bitrev[i]] = t;
		}
	for (len = 2; len <= NFFT; len <<= 1) {
		int half = len / 2, step = NFFT / len;

		for (i = 0; i < NFFT; i += len)
			for (k = 0; k < half; k++) {
				double c = cosv[k * step], s = sinv[k * step];
				double *ar = re + i + k, *ai = im + i + k;
				double *br = ar + half, *bi = ai + half;
				double tr = *br * c - *bi * s;
				double ti = *br * s + *bi * c;

				*br = *ar - tr;
				*bi = *ai - ti;
				*ar += tr;
				*ai += ti;
			}
	}
}

/* Welch PSD of n samples of x, y, z (m/s^2), summed over the axes. */
static void psd(const double (*x)[3], int n, double *p)
{
	static double re[NFFT], im[NFFT];
	int segs = 0, i, k, a, s;

	memset(p, 0, NBIN * sizeof(*p));
	for (s = 0; s + NFFT <= n; s += NFFT / 2, segs++)
		for (a = 0; a < 3; a++) {
			double mean = 0;

			for (i = 0; i < NFFT; i++)
				mean += x[s + i][a];
			mean /= NFFT;
			for (i = 0; i < NFFT; i++) {
				re[i] = (x[s + i][a] - mean) * hann[i];
				im[i] = 0;
			}
			fft(re, im);
			for (k = 0; k < NBIN; k++)
				p[k] += re[k] * re[k] + im[k] * im[k];
		}
	/* numpy's code doubles every bin, DC and Nyquist included. */
	for (k = 0; k < NBIN; k++)
		p[k] *= 2 / hann_norm / segs;
}

static int cmp(const void *a, const void *b)
{
	double x = *(const double *)a, y = *(const double *)b;

	return (x > y) - (x < y);
}

/* numpy.median */
static double median(double *v, int n)
{
	qsort(v, n, sizeof(*v), cmp);
	return n % 2 ? v[n / 2] : 0.5 * (v[n / 2 - 1] + v[n / 2]);
}

struct feat {
	float bands[BANDS];     /* model input */
	double peak, peak_hz;   /* strongest bin in the rotation band */
	double ratio;           /* peak / median of the rotation band */
};

static void features(const double *p, struct feat *f)
{
	double v[NBIN];
	int b, k, n;

	for (b = 0; b < BANDS; b++) {
		n = 0;
		for (k = 0; k < NBIN; k++) {
			double hz = k * fs / NFFT;

			if (hz >= edges[b] && hz < edges[b + 1])
				v[n++] = p[k];
		}
		f->bands[b] = (float)log10(median(v, n));
	}
	n = 0;
	f->peak = -1;
	f->peak_hz = 0;
	for (k = 0; k < NBIN; k++) {
		double hz = k * fs / NFFT;

		if (hz >= rot_lo && hz <= rot_hi) {
			if (p[k] > f->peak) {
				f->peak = p[k];
				f->peak_hz = hz;
			}
			v[n++] = p[k];
		}
	}
	f->ratio = f->peak / median(v, n);
}

/* ---- model ---- */

#ifndef NO_ORT
static const OrtApi *ort;
static OrtSession *session;
static OrtMemoryInfo *meminfo;

static void check(OrtStatus *st)
{
	if (st) {
		fprintf(stderr, "vibmon: onnxruntime: %s\n",
			ort->GetErrorMessage(st));
		exit(1);
	}
}

static void model_load(const char *path)
{
	OrtEnv *env;
	OrtSessionOptions *opt;

	ort = OrtGetApiBase()->GetApi(ORT_API_VERSION);
	check(ort->CreateEnv(ORT_LOGGING_LEVEL_WARNING, "vibmon", &env));
	check(ort->CreateSessionOptions(&opt));
	/* One window of 16 numbers: more threads only add overhead. */
	check(ort->SetIntraOpNumThreads(opt, 1));
	check(ort->SetInterOpNumThreads(opt, 1));
	check(ort->SetSessionGraphOptimizationLevel(opt, ORT_ENABLE_ALL));
	check(ort->CreateSession(env, path, opt, &session));
	check(ort->CreateCpuMemoryInfo(OrtArenaAllocator, OrtMemTypeDefault,
				       &meminfo));
	ort->ReleaseSessionOptions(opt);
}

static double model_score(float *bands)
{
	static const int64_t shape[2] = { 1, BANDS };
	static const char *in_names[] = { "bands" }, *out_names[] = { "score" };
	OrtValue *in = NULL, *out = NULL;
	float *s;
	double r;

	check(ort->CreateTensorWithDataAsOrtValue(meminfo, bands,
			BANDS * sizeof(float), shape, 2,
			ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT, &in));
	check(ort->Run(session, NULL, in_names, (const OrtValue *const *)&in,
		       1, out_names, 1, &out));
	check(ort->GetTensorMutableData(out, (void **)&s));
	r = s[0];
	ort->ReleaseValue(out);
	ort->ReleaseValue(in);
	return r;
}
#else
static void model_load(const char *path)
{
	(void)path;
}

static double model_score(float *bands)
{
	(void)bands;
	return NAN;
}
#endif

/* ---- input ---- */

static int kmsg = -1;

static void sysfs(const char *attr, const char *val)
{
	char path[128];
	int fd;

	snprintf(path, sizeof(path), IIO "/%s", attr);
	fd = open(path, O_WRONLY);
	if (fd < 0 || write(fd, val, strlen(val)) < 0) {
		fprintf(stderr, "vibmon: %s: %s\n", path, strerror(errno));
		exit(1);
	}
	close(fd);
}

static void device_stop(void)
{
	int fd = open(IIO "/buffer/enable", O_WRONLY);

	if (fd >= 0) {
		ssize_t r = write(fd, "0", 1);

		(void)r;        /* fails if it is already off */
		close(fd);
	}
}

/* As tools/record.sh: accel only, no timestamp, FIFO without trigger. */
static int device_open(void)
{
	static const char *ax = "xyz";
	char attr[64], buf[32];
	int i, fd;
	FILE *f;

	device_stop();
	for (i = 0; i < 3; i++) {
		snprintf(attr, sizeof(attr), "scan_elements/in_accel_%c_en", ax[i]);
		sysfs(attr, "1");
		snprintf(attr, sizeof(attr), "scan_elements/in_anglvel_%c_en",
			 ax[i]);
		sysfs(attr, "0");
	}
	sysfs("scan_elements/in_timestamp_en", "0");
	sysfs("in_accel_sampling_frequency", "1600");
	sysfs("buffer/length", "4096");
	sysfs("trigger/current_trigger", "\n");
	sysfs("buffer/watermark", "64");

	f = fopen(IIO "/in_accel_scale", "r");
	if (f && fgets(buf, sizeof(buf), f) &&
	    fabs(strtod(buf, NULL) - scale) > 1e-3 * scale)
		fprintf(stderr, "vibmon: warning: sensor scale %s differs from "
			"the model's %g\n", buf, scale);
	if (f)
		fclose(f);

	/* The driver logs FIFO overflows to the kernel log: watch it. */
	kmsg = open("/dev/kmsg", O_RDONLY | O_NONBLOCK);
	if (kmsg >= 0)
		lseek(kmsg, 0, SEEK_END);

	fd = open(DEV, O_RDONLY);
	if (fd < 0) {
		fprintf(stderr, "vibmon: " DEV ": %s\n", strerror(errno));
		exit(1);
	}
	sysfs("buffer/enable", "1");
	return fd;
}

/* FIFO overflow messages logged since the last call. */
static int overflows(void)
{
	char rec[1024];
	ssize_t n;
	int c = 0;

	if (kmsg < 0)
		return 0;
	while ((n = read(kmsg, rec, sizeof(rec) - 1)) > 0 || (n < 0 && errno == EPIPE)) {
		if (n <= 0)
			continue;       /* EPIPE: records lost, keep reading */
		rec[n] = 0;
		if (strstr(rec, "FIFO overflow"))
			c++;
	}
	return c;
}

/* Fill n samples; returns 0 at the end of a file or on a signal. */
static int read_window(int fd, double (*x)[3], int n)
{
	static unsigned char buf[6 * 512];
	static int have;        /* bytes kept from the last read */
	int got = 0;

	while (got < n) {
		ssize_t r;
		int i, m;

		if (stop)
			return 0;
		r = read(fd, buf + have, sizeof(buf) - have);
		if (r < 0 && errno == EINTR)
			continue;
		if (r <= 0)
			return 0;
		have += r;
		m = have / 6;
		if (m > n - got)
			m = n - got;
		for (i = 0; i < m; i++, got++) {
			const unsigned char *s = buf + 6 * i;
			int a;

			for (a = 0; a < 3; a++)
				x[got][a] = (int16_t)(s[2 * a] | s[2 * a + 1] << 8)
					    * scale;
		}
		have -= 6 * m;
		memmove(buf, buf + 6 * m, have);
	}
	return 1;
}

/* ---- main ---- */

static void usage(void)
{
	fprintf(stderr, "usage: vibmon [-m model.onnx] [-c ae.json] "
		"[-f recording.bin] [-n windows] [-w hold_seconds] [-a windows] "
		"[-v] [-F]\n");
	exit(2);
}

int main(int argc, char **argv)
{
	const char *model = "/usr/share/vibmon/ae_int8.onnx";
	const char *conf = "/usr/share/vibmon/ae.json";
	const char *file = NULL;
	double hold = 180, hold_until = -1, t = 0, tf = 0, tm = 0;
	int max = 0, print_feat = 0, verbose = 0, opt, fd, n, w = 0, nae = 0;
	int nbase = 0, judged = 0, ov_total = 0, seen_off, was_running;
	int alarm_after = 3, run = 0, nalarm = 0, nalarms = 0;
	double (*x)[3], p[NBIN];
	struct rusage ru;

	while ((opt = getopt(argc, argv, "m:c:f:n:w:a:vFh")) != -1)
		switch (opt) {
		case 'm': model = optarg; break;
		case 'c': conf = optarg; break;
		case 'f': file = optarg; break;
		case 'n': max = atoi(optarg); break;
		case 'w': hold = atof(optarg); break;
		case 'a': alarm_after = atoi(optarg); break;
		case 'v': verbose = 1; break;
		case 'F': print_feat = 1; break;
		default: usage();
		}
	if (optind != argc || alarm_after < 1)
		usage();
	/* Live, the fan may have just been switched on: hold from the start,
	 * as after a fan-off window. A recording is taken to start settled. */
	seen_off = !file;
	was_running = !!file;

	load_settings(conf);
	fft_init();
	n = (int)lround(window_s * fs);
	x = malloc(sizeof(*x) * n);
	if (!x)
		die("out of memory");
	if (!print_feat)
		model_load(model);

	signal(SIGINT, on_signal);
	signal(SIGTERM, on_signal);
	if (file) {
		fd = open(file, O_RDONLY);
		if (fd < 0) {
			fprintf(stderr, "vibmon: %s: %s\n", file, strerror(errno));
			return 1;
		}
	} else {
		fd = device_open();
	}

	if (!print_feat)
		printf("# window %.0f s; model threshold %.3f, rotation-peak "
		       "threshold %.2e; hold %.0f s after switch-on%s; alarm "
		       "after %d FAULT windows in a row\n"
		       "#    t  verdict   score  alarm  rot Hz  rot peak  "
		       "baseline  feat ms  model ms%s\n",
		       window_s, threshold, rot_thr, hold,
		       file ? "" : " and start", alarm_after,
		       verbose ? "  16 log10 band medians" : "");
	fflush(stdout);

	while ((!max || w < max) && read_window(fd, x, n)) {
		struct feat f;
		double t0, t1, t2, score = NAN;
		const char *verdict, *base;
		char vbuf[32];
		int ov = file ? 0 : overflows();

		t0 = now();
		psd((const double (*)[3])x, n, p);
		features(p, &f);
		t1 = now();
		w++;
		t = w * window_s;       /* end of this window, s */
		ov_total += ov;
		tf += t1 - t0;

		if (print_feat) {
			int b;

			for (b = 0; b < BANDS; b++)
				printf("%.6f ", f.bands[b]);
			printf("%.6e\n", f.peak);
			continue;
		}

		if (f.ratio < RUN_RATIO) {
			verdict = "fan off";
			base = "-";
			seen_off = 1;
			was_running = 0;
			run = 0;
			printf("%6.0f  %-10s %6s  %-5s  %6s  %8.2e  %-8s  %7.2f  "
			       "%8s", t, verdict, "-", "-", "-", f.peak, base,
			       (t1 - t0) * 1e3, "-");
		} else {
			if (!was_running && seen_off)
				hold_until = t - window_s + hold;
			was_running = 1;
			score = model_score(f.bands);
			t2 = now();
			tm += t2 - t1;
			judged++;
			if (t <= hold_until) {
				snprintf(vbuf, sizeof(vbuf), "waiting %3.0f",
					 hold_until - t);
				verdict = vbuf;
				base = "-";
				run = 0;
			} else {
				verdict = score > threshold ? "FAULT" : "normal";
				base = f.peak > rot_thr ? "FAULT" : "normal";
				nae += score > threshold;
				nbase += f.peak > rot_thr;
				run = score > threshold ? run + 1 : 0;
				nalarm += run >= alarm_after;
				nalarms += run == alarm_after;
			}
			printf("%6.0f  %-10s %6.3f  %-5s  %6.1f  %8.2e  %-8s  %7.2f  "
			       "%8.3f", t, verdict, score,
			       run >= alarm_after ? "ALARM" : "-", f.peak_hz,
			       f.peak, base, (t1 - t0) * 1e3, (t2 - t1) * 1e3);
		}
		if (verbose) {
			int b;

			printf(" ");
			for (b = 0; b < BANDS; b++)
				printf(" %.3f", f.bands[b]);
		}
		if (ov)
			printf("  %d FIFO overflow(s)", ov);
		printf("\n");
		fflush(stdout);
	}

	if (!file)
		device_stop();
	if (!print_feat) {
		getrusage(RUSAGE_SELF, &ru);
		printf("# %d windows, model run on %d: FAULT %d, ALARM %d "
		       "windows (%d alarms), baseline FAULT %d; mean feat %.2f "
		       "ms, model %.3f ms; CPU %.2f s user %.2f s sys over %.0f "
		       "s; max RSS %ld KB; FIFO overflows %d\n", w, judged, nae,
		       nalarm, nalarms, nbase, w ? tf / w * 1e3 : 0,
		       judged ? tm / judged * 1e3 : 0,
		       ru.ru_utime.tv_sec + ru.ru_utime.tv_usec * 1e-6,
		       ru.ru_stime.tv_sec + ru.ru_stime.tv_usec * 1e-6, t,
		       ru.ru_maxrss, ov_total);
	}
	return 0;
}
