# Engine check: one pprof run driven by a JSON spec; writes a JSON summary (no row-level data).
#   Rscript profile_check.R '<spec json>'
# spec: data_file, out_file, y, x (array), provider, cutoff, statistic, n_groups
args <- commandArgs(trailingOnly = TRUE)
spec <- jsonlite::fromJSON(args[1])
suppressPackageStartupMessages(library(pprof))

t0 <- Sys.time()
d <- utils::read.csv(spec$data_file, stringsAsFactors = FALSE)
pd <- pp_data(d, y = spec$y, x = spec$x, provider = spec$provider, cutoff = spec$cutoff, message = FALSE)
fit <- fit_logistic_fe(pd)
s <- summary(fit)
tst <- test(fit, statistic = spec$statistic)
cal <- calibrate(tst, null_model("empirical", tst, n_groups = spec$n_groups))

levels <- c(-1, 0, 1)
counts <- function(flag) stats::setNames(as.list(as.integer(table(factor(flag, levels = levels)))), levels)
out <- list(
  pprof_version = as.character(utils::packageVersion("pprof")),
  rows = nrow(d),
  providers = length(unique(d[[spec$provider]])),
  beta = stats::setNames(as.list(round(s$estimate, 6)), s$covariate),
  flags_theoretical = counts(tst$flag),
  flags_empirical = counts(cal$flag),
  seconds = round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 2)
)
writeLines(jsonlite::toJSON(out, auto_unbox = TRUE, digits = NA), spec$out_file)
