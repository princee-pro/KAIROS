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
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.DigestOutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.util.Collections;
import java.util.Locale;
import java.util.UUID;

/**
 * Historical-only EUR/USD tick exporter for the KAIROS Foundation 0.4 pilot.
 *
 * <p>This strategy deliberately never calls IContext.getEngine(), reads account fields, or handles
 * orders. It requests one fixed historical interval through IHistory.readTicks and writes immutable
 * evidence files under JForex's approved files directory.
 */
public final class KairosHistoricalTickExporter implements IStrategy {
    private static final Instrument INSTRUMENT = Instrument.EURUSD;
    private static final long FROM_EPOCH_MS = Instant.parse("2024-01-08T00:00:00.000Z").toEpochMilli();
    private static final long TO_EPOCH_MS =
            Instant.parse("2024-01-14T23:59:59.999Z").toEpochMilli();
    private static final DateTimeFormatter UTC_MILLIS =
            new DateTimeFormatterBuilder().appendInstant(3).toFormatter(Locale.ROOT);
    private static final String CSV_HEADER =
            "callback_sequence,event_time_epoch_ms,event_time_utc,instrument,"
                    + "bid,ask,bid_volume,ask_volume\n";
    private static final long FLUSH_INTERVAL = 100_000L;

    private IContext context;
    private BufferedWriter ticksWriter;
    private BufferedWriter logWriter;
    private MessageDigest ticksDigest;
    private Path outputDirectory;
    private Path ticksPath;
    private Path manifestPath;
    private UUID runId;
    private Instant acquisitionStarted;
    private long callbackCount;
    private Long firstEventTime;
    private Long lastEventTime;
    private volatile long latestProgressPosition;
    private volatile boolean stopRequested;
    private boolean finalized;
    private Throwable failure;

    @Override
    public void onStart(final IContext strategyContext) throws JFException {
        this.context = strategyContext;
        this.runId = UUID.randomUUID();
        this.acquisitionStarted = Instant.now();

        try {
            outputDirectory = strategyContext
                    .getFilesDir()
                    .toPath()
                    .resolve("KAIROS")
                    .resolve("jforex-pilot-2024-01-08")
                    .resolve(runId.toString());
            Files.createDirectories(outputDirectory);
            ticksPath = outputDirectory.resolve("ticks.csv");
            manifestPath = outputDirectory.resolve("acquisition-manifest.json");
            final Path logPath = outputDirectory.resolve("exporter.log");

            logWriter = Files.newBufferedWriter(
                    logPath,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);
            ticksDigest = MessageDigest.getInstance("SHA-256");
            final OutputStream rawTicks = Files.newOutputStream(
                    ticksPath, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            final DigestOutputStream digestOutput = new DigestOutputStream(rawTicks, ticksDigest);
            ticksWriter = new BufferedWriter(
                    new OutputStreamWriter(digestOutput, StandardCharsets.UTF_8), 1 << 20);
            ticksWriter.write(CSV_HEADER);

            log("status=started");
            log("acquisition_run_id=" + runId);
            log("instrument=EUR/USD");
            log("requested_from_utc=" + formatUtc(FROM_EPOCH_MS));
            log("requested_to_inclusive_utc=" + formatUtc(TO_EPOCH_MS));
            log("acquisition_started_utc=" + formatUtc(acquisitionStarted));
            log("output_directory=" + outputDirectory.toAbsolutePath());
            logWriter.flush();

            strategyContext.getConsole().getOut().println(
                    "KAIROS historical export started. Private output: "
                            + outputDirectory.toAbsolutePath());
            strategyContext.setSubscribedInstruments(Collections.singleton(INSTRUMENT), true);
            final IHistory history = strategyContext.getHistory();
            history.readTicks(
                    INSTRUMENT,
                    FROM_EPOCH_MS,
                    TO_EPOCH_MS,
                    new TickListener(),
                    new ProgressListener());
        } catch (IOException | NoSuchAlgorithmException exc) {
            recordFailure(exc);
            closeQuietly(ticksWriter);
            closeQuietly(logWriter);
            throw new JFException("KAIROS exporter failed to start", exc);
        }
    }

    private final class TickListener implements LoadingDataListener {
        @Override
        public void newTick(
                final Instrument instrument,
                final long time,
                final double ask,
                final double bid,
                final double askVolume,
                final double bidVolume) {
            writeTick(instrument, time, ask, bid, askVolume, bidVolume);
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
        @Override
        public synchronized void dataLoaded(
                final long start,
                final long end,
                final long currentPosition,
                final String information) {
            latestProgressPosition = currentPosition;
        }

        @Override
        public void loadingFinished(
                final boolean allDataLoaded,
                final long start,
                final long end,
                final long currentPosition) {
            latestProgressPosition = currentPosition;
            finishExport(allDataLoaded, start, end, currentPosition);
            context.stop();
        }

        @Override
        public boolean stopJob() {
            return stopRequested || context.isStopped();
        }
    }

    private synchronized void writeTick(
            final Instrument instrument,
            final long time,
            final double ask,
            final double bid,
            final double askVolume,
            final double bidVolume) {
        if (finalized || failure != null) {
            return;
        }
        try {
            callbackCount += 1L;
            if (firstEventTime == null) {
                firstEventTime = time;
            }
            lastEventTime = time;
            ticksWriter.write(Long.toString(callbackCount));
            ticksWriter.write(',');
            ticksWriter.write(Long.toString(time));
            ticksWriter.write(',');
            ticksWriter.write(formatUtc(time));
            ticksWriter.write(',');
            ticksWriter.write(instrument.toString());
            ticksWriter.write(',');
            ticksWriter.write(Double.toString(bid));
            ticksWriter.write(',');
            ticksWriter.write(Double.toString(ask));
            ticksWriter.write(',');
            ticksWriter.write(Double.toString(bidVolume));
            ticksWriter.write(',');
            ticksWriter.write(Double.toString(askVolume));
            ticksWriter.write('\n');
            if (callbackCount % FLUSH_INTERVAL == 0L) {
                ticksWriter.flush();
                log("progress_callback_count=" + callbackCount);
                logWriter.flush();
            }
        } catch (IOException exc) {
            recordFailure(exc);
            stopRequested = true;
        }
    }

    private synchronized void finishExport(
            final boolean allDataLoaded,
            final long progressStart,
            final long progressEnd,
            final long progressPosition) {
        if (finalized) {
            return;
        }
        final Instant acquisitionFinished = Instant.now();
        try {
            if (ticksWriter != null) {
                ticksWriter.flush();
                ticksWriter.close();
                ticksWriter = null;
            }
        } catch (IOException exc) {
            recordFailure(exc);
        }

        final String ticksSha256 = toHex(ticksDigest.digest());
        final boolean complete = allDataLoaded && failure == null;
        try {
            log("status=finished");
            log("all_data_loaded=" + complete);
            log("callback_count=" + callbackCount);
            log("first_event_time_utc=" + nullableTime(firstEventTime));
            log("last_event_time_utc=" + nullableTime(lastEventTime));
            log("loading_progress_start=" + progressStart);
            log("loading_progress_end=" + progressEnd);
            log("loading_progress_position=" + progressPosition);
            log("ticks_csv_sha256=" + ticksSha256);
            log("acquisition_finished_utc=" + formatUtc(acquisitionFinished));
            if (failure != null) {
                log("error=" + safeError(failure));
            }
            writeManifest(complete, acquisitionFinished, ticksSha256);
            logWriter.flush();
            context.getConsole().getOut().println(
                    "KAIROS historical export finished. allDataLoaded="
                            + complete
                            + ", callbacks="
                            + callbackCount
                            + ", private output="
                            + outputDirectory.toAbsolutePath());
        } catch (IOException exc) {
            recordFailure(exc);
            context.getConsole().getErr().println("KAIROS exporter finalization failed: " + exc);
        } finally {
            closeQuietly(logWriter);
            logWriter = null;
            finalized = true;
        }
    }

    private void writeManifest(
            final boolean allDataLoaded,
            final Instant acquisitionFinished,
            final String ticksSha256)
            throws IOException {
        final String apiVersion = packageVersion(IStrategy.class);
        final String jforexVersion = firstNonBlank(
                System.getProperty("jforex.version"),
                System.getProperty("application.version"),
                "unknown");
        final String manifest = "{\n"
                + "  \"schema_version\": \"dukascopy_jforex_acquisition.v1\",\n"
                + "  \"source\": \"dukascopy-jforex-history\",\n"
                + "  \"instrument\": \"EUR/USD\",\n"
                + "  \"acquisition_run_id\": \"" + runId + "\",\n"
                + "  \"requested_from_utc\": \"" + formatUtc(FROM_EPOCH_MS) + "\",\n"
                + "  \"requested_to_inclusive_utc\": \"" + formatUtc(TO_EPOCH_MS) + "\",\n"
                + "  \"acquisition_started_utc\": \"" + formatUtc(acquisitionStarted) + "\",\n"
                + "  \"acquisition_finished_utc\": \"" + formatUtc(acquisitionFinished) + "\",\n"
                + "  \"jforex_version\": \"" + jsonEscape(jforexVersion) + "\",\n"
                + "  \"jforex_api_version\": \"" + jsonEscape(apiVersion) + "\",\n"
                + "  \"all_data_loaded\": " + allDataLoaded + ",\n"
                + "  \"callback_count\": " + callbackCount + ",\n"
                + "  \"ticks_csv_sha256\": \"" + ticksSha256 + "\",\n"
                + "  \"notes\": \"Unmodified IHistory.readTicks callback stream; no aggregation or gap filling.\"\n"
                + "}\n";
        try (BufferedWriter writer = Files.newBufferedWriter(
                manifestPath,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            writer.write(manifest);
        }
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

    private static String nullableTime(final Long epochMilliseconds) {
        return epochMilliseconds == null ? "none" : formatUtc(epochMilliseconds);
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
        if (ticksDigest != null && outputDirectory != null) {
            finishExport(false, FROM_EPOCH_MS, TO_EPOCH_MS, latestProgressPosition);
        }
    }

    @Override
    public void onTick(final Instrument instrument, final ITick tick) {
        // Live ticks are deliberately ignored; only IHistory.readTicks callbacks are exported.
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
}
