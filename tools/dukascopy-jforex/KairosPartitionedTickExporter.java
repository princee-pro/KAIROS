import com.dukascopy.api.Configurable;
import com.dukascopy.api.IAccount;
import com.dukascopy.api.IBar;
import com.dukascopy.api.IContext;
import com.dukascopy.api.IHistory;
import com.dukascopy.api.IMessage;
import com.dukascopy.api.IStrategy;
import com.dukascopy.api.ITick;
import com.dukascopy.api.Instrument;
import com.dukascopy.api.JFException;
import com.dukascopy.api.LoadingDataListener;
import com.dukascopy.api.LoadingProgressListener;
import com.dukascopy.api.OfferSide;
import com.dukascopy.api.Period;
import java.io.BufferedInputStream;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.DigestInputStream;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.zip.GZIPOutputStream;

/**
 * Historical-only, sequential, partitioned EUR/USD tick exporter for KAIROS.
 *
 * <p>The strategy never obtains an order engine, reads account fields, or submits an order. It
 * uses the official asynchronous IHistory.readTicks API one immutable UTC partition at a time.
 * Every raw gzip file and manifest is created with CREATE_NEW and frozen into a final batch
 * manifest. The defaults export only the already-approved one-week pilot; larger historical ranges
 * must be entered explicitly in the Local Run parameter dialog.
 */
public final class KairosPartitionedTickExporter implements IStrategy {
    private static final Instrument INSTRUMENT = Instrument.EURUSD;
    private static final long DAY_MS = 86_400_000L;
    private static final int MAX_PARTITIONS = 2_000;
    private static final long FLUSH_INTERVAL = 100_000L;
    private static final DateTimeFormatter UTC_MILLIS =
            new DateTimeFormatterBuilder().appendInstant(3).toFormatter(Locale.ROOT);
    private static final String CSV_HEADER =
            "callback_sequence,event_time_epoch_ms,event_time_utc,instrument,"
                    + "bid,ask,bid_volume,ask_volume\n";

    @Configurable(value = "From UTC (inclusive)")
    public String fromUtc = "2024-01-08T00:00:00.000Z";

    @Configurable(value = "To UTC (exclusive)")
    public String toExclusiveUtc = "2024-01-15T00:00:00.000Z";

    @Configurable(value = "Partition days")
    public int partitionDays = 7;

    private IContext context;
    private IHistory history;
    private UUID batchRunId;
    private Instant acquisitionStarted;
    private Instant requestedFrom;
    private Instant requestedToExclusive;
    private String jforexVersion;
    private String apiVersion;
    private Path batchDirectory;
    private Path planPath;
    private Path batchManifestPath;
    private BufferedWriter logWriter;
    private String planFileSha256;
    private final List<PartitionSpec> partitions = new ArrayList<PartitionSpec>();
    private final List<PartitionSummary> completed = new ArrayList<PartitionSummary>();
    private int currentIndex = -1;
    private PartitionSpec currentPartition;
    private Instant currentAcquisitionStarted;
    private Path currentTicksPath;
    private Path currentManifestPath;
    private BufferedWriter currentTicksWriter;
    private MessageDigest currentTicksDigest;
    private long currentCallbackCount;
    private Long currentFirstEventTime;
    private Long currentLastEventTime;
    private volatile long currentProgressPosition;
    private volatile boolean stopRequested;
    private boolean currentFinalized;
    private boolean batchFinalized;
    private Throwable failure;

    @Override
    public void onStart(final IContext strategyContext) throws JFException {
        context = strategyContext;
        history = strategyContext.getHistory();
        batchRunId = UUID.randomUUID();
        acquisitionStarted = Instant.now();
        jforexVersion = firstNonBlank(
                System.getProperty("jforex.version"),
                System.getProperty("application.version"),
                "unknown");
        apiVersion = packageVersion(IStrategy.class);

        try {
            buildPlan();
            final String planKey = fromUtc.substring(0, 10).replace("-", "")
                    + "_"
                    + toExclusiveUtc.substring(0, 10).replace("-", "")
                    + "_p"
                    + partitionDays
                    + "d";
            batchDirectory = strategyContext
                    .getFilesDir()
                    .toPath()
                    .resolve("KAIROS")
                    .resolve("jforex-partitioned")
                    .resolve(planKey)
                    .resolve(batchRunId.toString());
            Files.createDirectories(batchDirectory.resolve("partitions"));
            planPath = batchDirectory.resolve("acquisition-plan.json");
            batchManifestPath = batchDirectory.resolve("batch-manifest.json");
            logWriter = Files.newBufferedWriter(
                    batchDirectory.resolve("exporter.log"),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);
            writeCreateNew(planPath, planJson());
            planFileSha256 = sha256File(planPath);
            log("status=started");
            log("batch_run_id=" + batchRunId);
            log("requested_from_utc=" + fromUtc);
            log("requested_to_exclusive_utc=" + toExclusiveUtc);
            log("partition_days=" + partitionDays);
            log("partition_count=" + partitions.size());
            log("plan_file_sha256=" + planFileSha256);
            log("output_directory=" + batchDirectory.toAbsolutePath());
            logWriter.flush();
            strategyContext.getConsole().getOut().println(
                    "KAIROS partitioned export started. Private output: "
                            + batchDirectory.toAbsolutePath());
            strategyContext.setSubscribedInstruments(Collections.singleton(INSTRUMENT), true);
            requestNextPartition();
        } catch (IOException | NoSuchAlgorithmException | IllegalArgumentException exc) {
            recordFailure(exc);
            closeQuietly(currentTicksWriter);
            closeQuietly(logWriter);
            throw new JFException("KAIROS partitioned exporter failed to start", exc);
        }
    }

    private void buildPlan() {
        requestedFrom = parseCanonicalUtc(fromUtc, "fromUtc");
        requestedToExclusive = parseCanonicalUtc(toExclusiveUtc, "toExclusiveUtc");
        if (partitionDays < 1 || partitionDays > 31) {
            throw new IllegalArgumentException("partitionDays must be between 1 and 31");
        }
        final long fromMs = requestedFrom.toEpochMilli();
        final long toMs = requestedToExclusive.toEpochMilli();
        final long partitionMs = Math.multiplyExact((long) partitionDays, DAY_MS);
        if (fromMs % DAY_MS != 0L || toMs % DAY_MS != 0L) {
            throw new IllegalArgumentException("both boundaries must be 00:00:00.000 UTC");
        }
        if (toMs <= fromMs || (toMs - fromMs) % partitionMs != 0L) {
            throw new IllegalArgumentException(
                    "range must be positive and exactly divisible by partitionDays");
        }
        if (requestedToExclusive.isAfter(Instant.now())) {
            throw new IllegalArgumentException("toExclusiveUtc must not be in the future");
        }
        final long count = (toMs - fromMs) / partitionMs;
        if (count > MAX_PARTITIONS) {
            throw new IllegalArgumentException("partition count exceeds " + MAX_PARTITIONS);
        }
        partitions.clear();
        for (int index = 0; index < (int) count; index++) {
            final long start = fromMs + index * partitionMs;
            final long endExclusive = start + partitionMs;
            final String id = String.format(
                    Locale.ROOT,
                    "p%05d_%s_%s",
                    index,
                    formatUtc(start).substring(0, 10).replace("-", ""),
                    formatUtc(endExclusive).substring(0, 10).replace("-", ""));
            partitions.add(new PartitionSpec(index, id, start, endExclusive));
        }
    }

    private static Instant parseCanonicalUtc(final String value, final String fieldName) {
        final Instant parsed = Instant.parse(value);
        if (!formatUtc(parsed).equals(value)) {
            throw new IllegalArgumentException(
                    fieldName + " must use YYYY-MM-DDTHH:MM:SS.sssZ");
        }
        return parsed;
    }

    private synchronized void requestNextPartition() {
        if (failure != null || stopRequested) {
            finishBatch(false);
            context.stop();
            return;
        }
        currentIndex += 1;
        if (currentIndex >= partitions.size()) {
            finishBatch(true);
            context.stop();
            return;
        }
        currentPartition = partitions.get(currentIndex);
        currentAcquisitionStarted = Instant.now();
        currentCallbackCount = 0L;
        currentFirstEventTime = null;
        currentLastEventTime = null;
        currentProgressPosition = currentPartition.fromEpochMs;
        currentFinalized = false;
        try {
            final Path directory = batchDirectory.resolve("partitions").resolve(currentPartition.id);
            Files.createDirectories(directory);
            currentTicksPath = directory.resolve("ticks.csv.gz");
            currentManifestPath = directory.resolve("partition-manifest.json");
            currentTicksDigest = MessageDigest.getInstance("SHA-256");
            final OutputStream raw = Files.newOutputStream(
                    currentTicksPath,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);
            final DigestOutputStream digestOutput = new DigestOutputStream(raw, currentTicksDigest);
            final GZIPOutputStream gzipOutput = new GZIPOutputStream(digestOutput, 1 << 20);
            currentTicksWriter = new BufferedWriter(
                    new OutputStreamWriter(gzipOutput, StandardCharsets.UTF_8), 1 << 20);
            currentTicksWriter.write(CSV_HEADER);
            log("partition_started=" + currentPartition.id);
            log("partition_from_utc=" + formatUtc(currentPartition.fromEpochMs));
            log("partition_to_inclusive_utc=" + formatUtc(currentPartition.toInclusiveEpochMs));
            logWriter.flush();
            history.readTicks(
                    INSTRUMENT,
                    currentPartition.fromEpochMs,
                    currentPartition.toInclusiveEpochMs,
                    new TickListener(currentPartition.index),
                    new ProgressListener(currentPartition.index));
        } catch (IOException | NoSuchAlgorithmException | JFException exc) {
            recordFailure(exc);
            stopRequested = true;
            closeQuietly(currentTicksWriter);
            currentTicksWriter = null;
            currentFinalized = true;
            finishBatch(false);
            context.stop();
        }
    }

    private final class TickListener implements LoadingDataListener {
        private final int expectedIndex;

        TickListener(final int index) {
            expectedIndex = index;
        }

        @Override
        public void newTick(
                final Instrument instrument,
                final long time,
                final double ask,
                final double bid,
                final double askVolume,
                final double bidVolume) {
            writeTick(expectedIndex, instrument, time, ask, bid, askVolume, bidVolume);
        }

        @Override
        public void newBar(
                final Instrument instrument,
                final Period period,
                final OfferSide side,
                final long time,
                final double open,
                final double close,
                final double low,
                final double high,
                final double volume) {
            // readTicks does not deliver bars.
        }
    }

    private final class ProgressListener implements LoadingProgressListener {
        private final int expectedIndex;

        ProgressListener(final int index) {
            expectedIndex = index;
        }

        @Override
        public synchronized void dataLoaded(
                final long start,
                final long end,
                final long currentPosition,
                final String information) {
            if (expectedIndex == currentIndex) {
                currentProgressPosition = currentPosition;
            }
        }

        @Override
        public void loadingFinished(
                final boolean allDataLoaded,
                final long start,
                final long end,
                final long currentPosition) {
            synchronized (KairosPartitionedTickExporter.this) {
                if (expectedIndex != currentIndex || currentFinalized) {
                    recordFailure(new IllegalStateException("out-of-order loadingFinished callback"));
                    stopRequested = true;
                    finishBatch(false);
                    context.stop();
                    return;
                }
                currentProgressPosition = currentPosition;
                final boolean complete = allDataLoaded && failure == null;
                finishCurrentPartition(complete, start, end, currentPosition);
                if (!complete || failure != null) {
                    stopRequested = true;
                    finishBatch(false);
                    context.stop();
                    return;
                }
                requestNextPartition();
            }
        }

        @Override
        public boolean stopJob() {
            return stopRequested || context.isStopped();
        }
    }

    private synchronized void writeTick(
            final int expectedIndex,
            final Instrument instrument,
            final long time,
            final double ask,
            final double bid,
            final double askVolume,
            final double bidVolume) {
        if (currentFinalized || failure != null || expectedIndex != currentIndex) {
            return;
        }
        try {
            currentCallbackCount += 1L;
            if (currentFirstEventTime == null) {
                currentFirstEventTime = time;
            }
            currentLastEventTime = time;
            if (time < currentPartition.fromEpochMs || time > currentPartition.toInclusiveEpochMs) {
                recordFailure(new IllegalStateException("tick callback outside current partition"));
                stopRequested = true;
            }
            currentTicksWriter.write(Long.toString(currentCallbackCount));
            currentTicksWriter.write(',');
            currentTicksWriter.write(Long.toString(time));
            currentTicksWriter.write(',');
            currentTicksWriter.write(formatUtc(time));
            currentTicksWriter.write(',');
            currentTicksWriter.write(instrument.toString());
            currentTicksWriter.write(',');
            currentTicksWriter.write(Double.toString(bid));
            currentTicksWriter.write(',');
            currentTicksWriter.write(Double.toString(ask));
            currentTicksWriter.write(',');
            currentTicksWriter.write(Double.toString(bidVolume));
            currentTicksWriter.write(',');
            currentTicksWriter.write(Double.toString(askVolume));
            currentTicksWriter.write('\n');
            if (currentCallbackCount % FLUSH_INTERVAL == 0L) {
                currentTicksWriter.flush();
                log("partition_progress=" + currentPartition.id + ":" + currentCallbackCount);
                logWriter.flush();
            }
        } catch (IOException exc) {
            recordFailure(exc);
            stopRequested = true;
        }
    }

    private synchronized void finishCurrentPartition(
            final boolean allDataLoaded,
            final long progressStart,
            final long progressEnd,
            final long progressPosition) {
        if (currentFinalized || currentPartition == null) {
            return;
        }
        final Instant finished = Instant.now();
        try {
            if (currentTicksWriter != null) {
                currentTicksWriter.flush();
                currentTicksWriter.close();
                currentTicksWriter = null;
            }
            final String ticksSha256 = toHex(currentTicksDigest.digest());
            final long ticksSize = Files.size(currentTicksPath);
            final boolean complete = allDataLoaded && failure == null;
            final String manifest = partitionManifestJson(
                    complete,
                    finished,
                    progressStart,
                    progressEnd,
                    progressPosition,
                    ticksSize,
                    ticksSha256);
            writeCreateNew(currentManifestPath, manifest);
            final String manifestSha256 = sha256File(currentManifestPath);
            completed.add(new PartitionSummary(
                    currentPartition,
                    ticksSize,
                    ticksSha256,
                    manifestSha256,
                    currentCallbackCount,
                    currentFirstEventTime,
                    currentLastEventTime,
                    complete));
            log("partition_finished=" + currentPartition.id);
            log("partition_all_data_loaded=" + complete);
            log("partition_callback_count=" + currentCallbackCount);
            log("partition_ticks_sha256=" + ticksSha256);
            logWriter.flush();
        } catch (IOException | NoSuchAlgorithmException exc) {
            recordFailure(exc);
        } finally {
            currentFinalized = true;
            closeQuietly(currentTicksWriter);
            currentTicksWriter = null;
        }
    }

    private synchronized void finishBatch(final boolean requestedSuccess) {
        if (batchFinalized || batchDirectory == null) {
            return;
        }
        final Instant finished = Instant.now();
        final boolean complete = requestedSuccess
                && failure == null
                && completed.size() == partitions.size()
                && allCompletedPartitionsLoaded();
        try {
            writeCreateNew(batchManifestPath, batchManifestJson(complete, finished));
            log("status=finished");
            log("all_partitions_loaded=" + complete);
            log("completed_partitions=" + completed.size());
            log("total_callback_count=" + totalCallbackCount());
            log("batch_manifest_sha256=" + sha256File(batchManifestPath));
            if (failure != null) {
                log("error=" + safeError(failure));
            }
            logWriter.flush();
            context.getConsole().getOut().println(
                    "KAIROS partitioned export finished. allPartitionsLoaded="
                            + complete
                            + ", partitions="
                            + completed.size()
                            + ", callbacks="
                            + totalCallbackCount()
                            + ", private output="
                            + batchDirectory.toAbsolutePath());
        } catch (IOException | NoSuchAlgorithmException exc) {
            recordFailure(exc);
            context.getConsole().getErr().println("KAIROS batch finalization failed: " + exc);
        } finally {
            batchFinalized = true;
            closeQuietly(logWriter);
            logWriter = null;
        }
    }

    private boolean allCompletedPartitionsLoaded() {
        for (PartitionSummary item : completed) {
            if (!item.allDataLoaded) {
                return false;
            }
        }
        return true;
    }

    private long totalCallbackCount() {
        long total = 0L;
        for (PartitionSummary item : completed) {
            total += item.callbackCount;
        }
        return total;
    }

    private String planJson() {
        final StringBuilder value = new StringBuilder();
        value.append("{\n")
                .append("  \"schema_version\": \"dukascopy_jforex_plan.v1\",\n")
                .append("  \"source\": \"dukascopy-jforex-history\",\n")
                .append("  \"instrument\": \"EUR/USD\",\n")
                .append("  \"interval_semantics\": \"[from,to)\",\n")
                .append("  \"partition_scheme\": \"FIXED_UTC_DAYS\",\n")
                .append("  \"partition_days\": ").append(partitionDays).append(",\n")
                .append("  \"compression\": \"GZIP\",\n")
                .append("  \"tick_format\": \"UTF-8 CSV\",\n")
                .append("  \"requested_from_utc\": \"").append(fromUtc).append("\",\n")
                .append("  \"requested_to_exclusive_utc\": \"")
                .append(toExclusiveUtc)
                .append("\",\n")
                .append("  \"partitions\": [\n");
        for (int index = 0; index < partitions.size(); index++) {
            final PartitionSpec item = partitions.get(index);
            value.append("    {\n")
                    .append("      \"partition_index\": ").append(item.index).append(",\n")
                    .append("      \"partition_id\": \"").append(item.id).append("\",\n")
                    .append("      \"requested_from_utc\": \"")
                    .append(formatUtc(item.fromEpochMs))
                    .append("\",\n")
                    .append("      \"requested_to_exclusive_utc\": \"")
                    .append(formatUtc(item.toExclusiveEpochMs))
                    .append("\",\n")
                    .append("      \"requested_to_inclusive_utc\": \"")
                    .append(formatUtc(item.toInclusiveEpochMs))
                    .append("\"\n")
                    .append("    }");
            value.append(index + 1 == partitions.size() ? "\n" : ",\n");
        }
        return value.append("  ]\n}\n").toString();
    }

    private String partitionManifestJson(
            final boolean allDataLoaded,
            final Instant finished,
            final long progressStart,
            final long progressEnd,
            final long progressPosition,
            final long ticksSize,
            final String ticksSha256) {
        return "{\n"
                + "  \"schema_version\": \"dukascopy_jforex_partition.v1\",\n"
                + "  \"source\": \"dukascopy-jforex-history\",\n"
                + "  \"instrument\": \"EUR/USD\",\n"
                + "  \"batch_run_id\": \"" + batchRunId + "\",\n"
                + "  \"plan_file_sha256\": \"" + planFileSha256 + "\",\n"
                + "  \"partition_index\": " + currentPartition.index + ",\n"
                + "  \"partition_id\": \"" + currentPartition.id + "\",\n"
                + "  \"requested_from_utc\": \""
                + formatUtc(currentPartition.fromEpochMs) + "\",\n"
                + "  \"requested_to_exclusive_utc\": \""
                + formatUtc(currentPartition.toExclusiveEpochMs) + "\",\n"
                + "  \"requested_to_inclusive_utc\": \""
                + formatUtc(currentPartition.toInclusiveEpochMs) + "\",\n"
                + "  \"acquisition_started_utc\": \""
                + formatUtc(currentAcquisitionStarted) + "\",\n"
                + "  \"acquisition_finished_utc\": \"" + formatUtc(finished) + "\",\n"
                + "  \"jforex_version\": \"" + jsonEscape(jforexVersion) + "\",\n"
                + "  \"jforex_api_version\": \"" + jsonEscape(apiVersion) + "\",\n"
                + "  \"loading_progress_start\": " + progressStart + ",\n"
                + "  \"loading_progress_end\": " + progressEnd + ",\n"
                + "  \"loading_progress_position\": " + progressPosition + ",\n"
                + "  \"all_data_loaded\": " + allDataLoaded + ",\n"
                + "  \"callback_count\": " + currentCallbackCount + ",\n"
                + "  \"first_event_time_utc\": " + nullableJsonTime(currentFirstEventTime) + ",\n"
                + "  \"last_event_time_utc\": " + nullableJsonTime(currentLastEventTime) + ",\n"
                + "  \"ticks_file\": \"ticks.csv.gz\",\n"
                + "  \"ticks_size_bytes\": " + ticksSize + ",\n"
                + "  \"ticks_sha256\": \"" + ticksSha256 + "\",\n"
                + "  \"content_encoding\": \"gzip+utf-8-csv\",\n"
                + "  \"notes\": \"Unmodified IHistory.readTicks callbacks; no aggregation,"
                + " interpolation, gap filling, or smoothing.\"\n"
                + "}\n";
    }

    private String batchManifestJson(final boolean allPartitionsLoaded, final Instant finished) {
        final StringBuilder value = new StringBuilder();
        value.append("{\n")
                .append("  \"schema_version\": \"dukascopy_jforex_batch.v1\",\n")
                .append("  \"source\": \"dukascopy-jforex-history\",\n")
                .append("  \"instrument\": \"EUR/USD\",\n")
                .append("  \"batch_run_id\": \"").append(batchRunId).append("\",\n")
                .append("  \"plan_file\": \"acquisition-plan.json\",\n")
                .append("  \"plan_file_sha256\": \"").append(planFileSha256).append("\",\n")
                .append("  \"requested_from_utc\": \"").append(fromUtc).append("\",\n")
                .append("  \"requested_to_exclusive_utc\": \"")
                .append(toExclusiveUtc)
                .append("\",\n")
                .append("  \"partition_days\": ").append(partitionDays).append(",\n")
                .append("  \"compression\": \"GZIP\",\n")
                .append("  \"acquisition_started_utc\": \"")
                .append(formatUtc(acquisitionStarted))
                .append("\",\n")
                .append("  \"acquisition_finished_utc\": \"")
                .append(formatUtc(finished))
                .append("\",\n")
                .append("  \"jforex_version\": \"").append(jsonEscape(jforexVersion))
                .append("\",\n")
                .append("  \"jforex_api_version\": \"").append(jsonEscape(apiVersion))
                .append("\",\n")
                .append("  \"all_partitions_loaded\": ").append(allPartitionsLoaded)
                .append(",\n")
                .append("  \"partition_count\": ").append(completed.size()).append(",\n")
                .append("  \"total_callback_count\": ").append(totalCallbackCount())
                .append(",\n")
                .append("  \"partitions\": [\n");
        for (int index = 0; index < completed.size(); index++) {
            final PartitionSummary item = completed.get(index);
            value.append("    {\n")
                    .append("      \"partition_index\": ").append(item.spec.index).append(",\n")
                    .append("      \"partition_id\": \"").append(item.spec.id).append("\",\n")
                    .append("      \"ticks_path\": \"partitions/").append(item.spec.id)
                    .append("/ticks.csv.gz\",\n")
                    .append("      \"manifest_path\": \"partitions/").append(item.spec.id)
                    .append("/partition-manifest.json\",\n")
                    .append("      \"ticks_size_bytes\": ").append(item.ticksSize).append(",\n")
                    .append("      \"ticks_sha256\": \"").append(item.ticksSha256)
                    .append("\",\n")
                    .append("      \"partition_manifest_sha256\": \"")
                    .append(item.manifestSha256)
                    .append("\",\n")
                    .append("      \"callback_count\": ").append(item.callbackCount)
                    .append(",\n")
                    .append("      \"first_event_time_utc\": ")
                    .append(nullableJsonTime(item.firstEventTime))
                    .append(",\n")
                    .append("      \"last_event_time_utc\": ")
                    .append(nullableJsonTime(item.lastEventTime))
                    .append(",\n")
                    .append("      \"all_data_loaded\": ").append(item.allDataLoaded)
                    .append("\n")
                    .append("    }");
            value.append(index + 1 == completed.size() ? "\n" : ",\n");
        }
        return value.append("  ]\n}\n").toString();
    }

    private static void writeCreateNew(final Path path, final String value) throws IOException {
        try (BufferedWriter writer = Files.newBufferedWriter(
                path,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            writer.write(value);
        }
    }

    private static String sha256File(final Path path)
            throws IOException, NoSuchAlgorithmException {
        final MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new BufferedInputStream(Files.newInputStream(path));
                DigestInputStream digestInput = new DigestInputStream(input, digest)) {
            final byte[] buffer = new byte[1 << 20];
            while (digestInput.read(buffer) != -1) {
                // DigestInputStream updates the digest.
            }
        }
        return toHex(digest.digest());
    }

    private static String packageVersion(final Class<?> type) {
        final Package typePackage = type.getPackage();
        if (typePackage == null) {
            return "unknown";
        }
        return firstNonBlank(typePackage.getImplementationVersion(), "unknown");
    }

    private static String firstNonBlank(final String... candidates) {
        for (String candidate : candidates) {
            if (candidate != null && !candidate.trim().isEmpty()) {
                return candidate.trim();
            }
        }
        return "unknown";
    }

    private static String jsonEscape(final String value) {
        return value
                .replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\r", "\\r")
                .replace("\n", "\\n")
                .replace("\t", "\\t");
    }

    private static String formatUtc(final long epochMilliseconds) {
        return UTC_MILLIS.format(Instant.ofEpochMilli(epochMilliseconds));
    }

    private static String formatUtc(final Instant instant) {
        return UTC_MILLIS.format(instant);
    }

    private static String nullableJsonTime(final Long epochMilliseconds) {
        return epochMilliseconds == null ? "null" : "\"" + formatUtc(epochMilliseconds) + "\"";
    }

    private static String toHex(final byte[] value) {
        final StringBuilder result = new StringBuilder(value.length * 2);
        for (byte item : value) {
            result.append(String.format(Locale.ROOT, "%02x", item & 0xff));
        }
        return result.toString();
    }

    private synchronized void log(final String message) throws IOException {
        if (logWriter != null) {
            logWriter.write(formatUtc(Instant.now()));
            logWriter.write(' ');
            logWriter.write(message);
            logWriter.write('\n');
        }
    }

    private synchronized void recordFailure(final Throwable throwable) {
        if (failure == null) {
            failure = throwable;
        }
        try {
            log("error=" + safeError(throwable));
            if (logWriter != null) {
                logWriter.flush();
            }
        } catch (IOException ignored) {
            // The original failure remains authoritative.
        }
    }

    private static String safeError(final Throwable throwable) {
        final String message = throwable.getMessage() == null ? "no message" : throwable.getMessage();
        return throwable.getClass().getName() + ": " + message.replace('\n', ' ').replace('\r', ' ');
    }

    private static void closeQuietly(final BufferedWriter writer) {
        if (writer == null) {
            return;
        }
        try {
            writer.close();
        } catch (IOException ignored) {
            // A prior error is already being handled.
        }
    }

    @Override
    public void onStop() {
        stopRequested = true;
        if (!currentFinalized && currentPartition != null) {
            finishCurrentPartition(
                    false,
                    currentPartition.fromEpochMs,
                    currentPartition.toInclusiveEpochMs,
                    currentProgressPosition);
        }
        finishBatch(false);
    }

    @Override
    public void onTick(final Instrument instrument, final ITick tick) {
        // Live ticks are deliberately ignored; only historical callbacks are exported.
    }

    @Override
    public void onBar(
            final Instrument instrument,
            final Period period,
            final IBar askBar,
            final IBar bidBar) {
        // No bar data are requested or used.
    }

    @Override
    public void onMessage(final IMessage message) {
        // No order or engine interaction exists in this exporter.
    }

    @Override
    public void onAccount(final IAccount account) {
        // Account data are deliberately ignored.
    }

    private static final class PartitionSpec {
        private final int index;
        private final String id;
        private final long fromEpochMs;
        private final long toExclusiveEpochMs;
        private final long toInclusiveEpochMs;

        PartitionSpec(final int index, final String id, final long from, final long toExclusive) {
            this.index = index;
            this.id = id;
            fromEpochMs = from;
            toExclusiveEpochMs = toExclusive;
            toInclusiveEpochMs = toExclusive - 1L;
        }
    }

    private static final class PartitionSummary {
        private final PartitionSpec spec;
        private final long ticksSize;
        private final String ticksSha256;
        private final String manifestSha256;
        private final long callbackCount;
        private final Long firstEventTime;
        private final Long lastEventTime;
        private final boolean allDataLoaded;

        PartitionSummary(
                final PartitionSpec spec,
                final long ticksSize,
                final String ticksSha256,
                final String manifestSha256,
                final long callbackCount,
                final Long firstEventTime,
                final Long lastEventTime,
                final boolean allDataLoaded) {
            this.spec = spec;
            this.ticksSize = ticksSize;
            this.ticksSha256 = ticksSha256;
            this.manifestSha256 = manifestSha256;
            this.callbackCount = callbackCount;
            this.firstEventTime = firstEventTime;
            this.lastEventTime = lastEventTime;
            this.allDataLoaded = allDataLoaded;
        }
    }
}
