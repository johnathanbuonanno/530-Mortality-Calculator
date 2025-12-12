# Trauma data → clean “master” CSVs for small web app
# Output: master_core.csv, master_conditions.csv, master_all.csv


#Install/load packages
pkgs <- c("data.table", "dplyr", "tidyr", "stringr", "readr", "janitor")
for (p in pkgs) if (!requireNamespace(p, quietly = TRUE)) install.packages(p)
library(data.table); library(dplyr); library(tidyr); library(stringr); library(readr); library(janitor)

#Paths
base_dir <- "C:/Users/johnn/Documents/BMI 530/CSV"
out_dir  <- base_dir

#Helper to safely fread
sfread <- function(path, ...) {
  if (!file.exists(path)) stop(paste("File not found:", path))
  data.table::fread(path, na.strings = c("", "NA", "N/A", "NULL"), ...)
}

#Input files
f_trauma         <- file.path(base_dir, "PUF_TRAUMA.csv")
f_preexist       <- file.path(base_dir, "PUF_PREEXISTINGCONDITIONS.csv")
f_ecode_lookup   <- file.path(base_dir, "PUF_ECODE_LOOKUP.csv")          # maps e-codes → mechanism labels
f_lookup_formats <- file.path(base_dir, "PUF_TRAUMA_LOOKUP.csv")         # general formats (incl. PreExistingCondition)

#Read data
trauma <- sfread(f_trauma) %>% clean_names()
preex  <- sfread(f_preexist) %>% clean_names()
ecodeL <- if (file.exists(f_ecode_lookup))   sfread(f_ecode_lookup)   %>% clean_names() else NULL
fmtL   <- if (file.exists(f_lookup_formats)) sfread(f_lookup_formats) %>% clean_names() else NULL

#Helper: build condition dictionary from lookup
get_condition_dictionary <- function(fmtL) {
  if (is.null(fmtL)) return(NULL)
  nms <- names(fmtL)
  # Expect standard trauma formats structure
  if (!all(c("fmt_name", "start", "label") %in% nms)) return(NULL)
  
  fmtL %>%
    dplyr::filter(tolower(fmt_name) == "preexistingcondition") %>%
    dplyr::transmute(
      pre_code = as.character(start),
      condition_name = as.character(label)
    ) %>%
    dplyr::distinct()
}

cond_dict <- get_condition_dictionary(fmtL)

#Normalize key names (inc_key casing differs sometimes)
find_inc_key <- function(df) {
  nk <- names(df)
  cand <- nk[grepl("^inc_?key$", nk, ignore.case = TRUE)]
  if (length(cand) == 0) stop("Could not find inc_key column.")
  cand[1]
}
inc_col_trauma <- find_inc_key(trauma)
inc_col_preex  <- find_inc_key(preex)

#rename to inc_key
trauma <- trauma %>% rename(inc_key = all_of(inc_col_trauma))
preex  <- preex  %>% rename(inc_key = all_of(inc_col_preex))

#Outcome: Mortality from HOSPDISCHARGEDISPOSITION == 5
hdd_col <- names(trauma)[grepl("^hospdischargedisposition$", names(trauma), ignore.case = TRUE)]
if (length(hdd_col) == 0) stop("HOSPDISCHARGEDISPOSITION column not found in PUF_TRAUMA.csv")
trauma <- trauma %>% rename(hospdischargedisposition = all_of(hdd_col[1]))

trauma <- trauma %>%
  mutate(
    mortality = as.integer(hospdischargedisposition == 5)
  )

#Basic demographics
age_col <- names(trauma)[grepl("^age_years$", names(trauma), ignore.case = TRUE)]
if (length(age_col) == 0) stop("AgeYears column not found")
trauma <- trauma %>% rename(age_years = all_of(age_col[1]))

sex_col <- names(trauma)[grepl("^sex$", names(trauma), ignore.case = TRUE)]
if (length(sex_col) == 0) stop("SEX column not found")
trauma <- trauma %>% rename(sex_code = all_of(sex_col[1]))

trauma <- trauma %>%
  mutate(
    sex = dplyr::case_when(
      sex_code %in% c(1, "1") ~ "Male",
      sex_code %in% c(2, "2") ~ "Female",
      TRUE ~ NA_character_
    )
  )

#GCS MOTOR
# After clean_names(), likely column is gcs_motor or similar
gcs_motor_col <- names(trauma)[grepl("gcs_motor|gcsmotor", names(trauma), ignore.case = TRUE)]

if (length(gcs_motor_col) > 0) {
  message("Using GCS motor column: ", gcs_motor_col[1])
  trauma$gcs_motor <- suppressWarnings(as.numeric(trauma[[gcs_motor_col[1]]]))
} else {
  warning("No explicit GCS motor column found; gcs_motor will be NA.")
  trauma$gcs_motor <- NA_real_
}

#Trauma Level
verif_col <- names(trauma)[grepl("^verificationlevel$", names(trauma), ignore.case = TRUE)]
if (length(verif_col) == 0) stop("VERIFICATIONLEVEL column not found")
trauma <- trauma %>% rename(verificationlevel = all_of(verif_col[1]))

trauma <- trauma %>%
  mutate(
    trauma_level_num = suppressWarnings(as.integer(verificationlevel)),
    trauma_level = dplyr::case_when(
      trauma_level_num == 1 ~ "I",
      trauma_level_num == 2 ~ "II",
      trauma_level_num == 3 ~ "III",
      trauma_level_num == 4 ~ "IV",
      TRUE ~ NA_character_
    )
  )

#Trauma Type
ecode_candidates <- c("primaryecodeicd10", "additionalecode1", "additionalecode2")
ecode_col <- intersect(ecode_candidates, names(trauma))
trauma <- trauma %>% mutate(primary_ecode = NA_character_)
for (ec in ecode_col) {
  trauma$primary_ecode[is.na(trauma$primary_ecode)] <- trauma[[ec]][is.na(trauma$primary_ecode)]
}
trauma$primary_ecode <- toupper(trauma$primary_ecode)

derive_mechanism <- function(ecode_vec, ecode_lookup_df) {
  if (is.null(ecode_lookup_df)) return(rep(NA_character_, length(ecode_vec)))
  # after clean_names, expect something like custom ecode lookup:
  code_col <- dplyr::case_when(
    "ecode" %in% names(ecode_lookup_df) ~ "ecode",
    "e_code" %in% names(ecode_lookup_df) ~ "e_code",
    "primaryecodeicd10" %in% names(ecode_lookup_df) ~ "primaryecodeicd10",
    TRUE ~ names(ecode_lookup_df)[1]
  )
  mech_col <- dplyr::case_when(
    "mechanism" %in% names(ecode_lookup_df) ~ "mechanism",
    "mechanism_category" %in% names(ecode_lookup_df) ~ "mechanism_category",
    TRUE ~ names(ecode_lookup_df)[2]
  )
  lk <- ecode_lookup_df %>%
    mutate(across(all_of(code_col), toupper))
  mm <- lk %>% select(code = all_of(code_col), mechanism = all_of(mech_col)) %>% distinct()
  out <- tibble(primary_ecode = toupper(ecode_vec)) %>%
    dplyr::left_join(mm, by = c("primary_ecode" = "code")) %>%
    dplyr::pull(mechanism)
  out
}

trauma$mechanism_raw <- derive_mechanism(trauma$primary_ecode, ecodeL)

simplify_mechanism <- function(mech, ecode) {
  m <- tolower(mech)
  e <- toupper(ecode)
  out <- ifelse(grepl("firearm|gun|fire arm|gunshot|gsw", m), "Firearm",
                ifelse(grepl("penetrat|stab|knife|sharp", m), "Penetrating",
                       ifelse(grepl("fall", m), "Fall",
                              ifelse(grepl("motor|traffic|transport|vehicle|mvc|pedestrian|bicycle|collision|impact", m), "Blunt",
                                     NA_character_))))
  out <- ifelse(is.na(out) & grepl("^V", e), "Blunt", out)
  out <- ifelse(is.na(out) & grepl("^W0?1|^W0?0|^W1[0-9]", e), "Fall", out)
  out <- ifelse(is.na(out) & grepl("^X93|^X94|^X95|^W34", e), "Firearm", out)
  out <- ifelse(is.na(out), "Other", out)
  out
}

trauma$trauma_type <- simplify_mechanism(trauma$mechanism_raw, trauma$primary_ecode)

# ---- Detailed mechanism for the model (more specific)
derive_mechanism_detailed <- function(mech, ecode) {
  m <- tolower(mech)
  e <- toupper(ecode)
  
  out <- ifelse(grepl("motorcycle", m), "Motorcycle Crash",
                ifelse(grepl("pedestrian", m), "Pedestrian Struck",
                       ifelse(grepl("firearm|gun|gunshot|gsw", m), "Firearm",
                              ifelse(grepl("stab|knife|sharp", m), "Stabbing",
                                     ifelse(grepl("fall", m), "Fall",
                                            ifelse(grepl("motor|traffic|transport|vehicle|mvc|collision", m), "Motor Vehicle Collision",
                                                   NA_character_))))))
  
  out <- ifelse(is.na(out) & grepl("^V2[0-9]", e), "Motor Vehicle Collision", out)
  out <- ifelse(is.na(out) & grepl("^V3[0-9]", e), "Motorcycle Crash", out)
  out <- ifelse(is.na(out) & grepl("^V0[1-9]", e), "Pedestrian Struck", out)
  out <- ifelse(is.na(out) & grepl("^W", e), "Fall", out)
  out <- ifelse(is.na(out) & grepl("^X93|^X94|^X95|^W34", e), "Firearm", out)
  
  out <- ifelse(is.na(out), "Other", out)
  out
}

trauma$mechanism <- derive_mechanism_detailed(trauma$mechanism_raw, trauma$primary_ecode)

#Pre-existing conditions
library(data.table)

ans_col  <- names(preex)[grepl("preexistingconditionanswer", names(preex), ignore.case = TRUE)]
cond_col <- names(preex)[grepl("^preexistingcondition$", names(preex), ignore.case = TRUE)]

preex <- preex %>%
  rename(pre_ans = all_of(ans_col[1]),
         pre_code = all_of(cond_col[1])) %>%
  mutate(pre_flag = case_when(
    pre_ans %in% c(1, "1") ~ 1L,
    pre_ans %in% c(2, "2") ~ 0L,
    TRUE ~ NA_integer_
  ))

#attach human-readable condition_name via cond_dict
if (!is.null(cond_dict)) {
  preex <- preex %>%
    mutate(pre_code_chr = as.character(pre_code)) %>%
    left_join(cond_dict, by = c("pre_code_chr" = "pre_code"))
} else {
  preex <- preex %>%
    mutate(condition_name = paste0("COND_", as.character(pre_code)))
}

preex <- preex %>%
  mutate(condition_name = ifelse(
    is.na(condition_name),
    paste0("COND_", as.character(pre_code)),
    condition_name
  ))

#conditions of interest
keep_conditions <- c(
  "Diabetes Mellitus",
  "Hypertension",
  "Congestive Heart Failure",
  "Current Smoker",
  "Currently Receiving Chemotherapy for Cancer",
  "Cirrhosis",
  "Dementia",
  "Alcohol Use Disorder",
  "Drug Use Disorder"
)

preex_filtered <- preex %>%
  dplyr::filter(condition_name %in% keep_conditions)

#Wide pivot
preex_dt <- as.data.table(preex_filtered)
preex_dt[, pre_flag := as.integer(pre_flag)]

preex_wide <- dcast(
  preex_dt,
  inc_key ~ condition_name,
  value.var = "pre_flag",
  fun.aggregate = function(x) as.integer(any(x == 1L))
)

#Clean names
preex_wide <- preex_wide %>%
  janitor::clean_names()

#idk why but had to rename drug_use_disorder -> substance_abuse_disorder for consistency with Python
if ("drug_use_disorder" %in% names(preex_wide)) {
  preex_wide <- preex_wide %>%
    dplyr::rename(substance_abuse_disorder = drug_use_disorder)
}

#Build master_conditions
master_conditions <- preex_wide

#Build master_core.csv
master_core <- trauma %>%
  transmute(
    inc_key,
    age_years = as.numeric(age_years),
    sex,
    trauma_level,
    trauma_type,
    mechanism,
    gcs_motor = as.numeric(gcs_motor),
    hospdischarge_code = as.integer(hospdischargedisposition),
    mortality = as.integer(mortality)
  )

#Join to produce master_all.csv
master_all <- master_core %>%
  left_join(master_conditions, by = "inc_key")

#Write output
write_csv(master_all,       file.path(out_dir, "master_all.csv"))

#Quick sanity prints
print(master_core %>% slice(1:5))
print(names(master_conditions))
print(master_all %>% slice(1:3))
