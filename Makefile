.PHONY: all install install-help force-install-section base mise update-fonts setup packages zinit_update doctor verify skills test completions

BASE=$(abspath $(dir $(lastword $(MAKEFILE_LIST))))

ZINIT_COMMIT_SHA=30514edc4a3e67229ce11306061ee92db9558cec
# renovate: datasource=github-release-attachments depName=jdx/mise versioning=semver-coerced
MISE_VERSION=v2026.10.12
MISE_INSTALLER_SHA256=bf200e2f408f7979083e931f1b6365676da88082cffdaeb655b6b422469dab2f

FONT_INSTALLER=$(BASE)/install-font
HEALTHCHECK=$(BASE)/bin/dotfiles-health-check
DOTFILES_FONTS_DIR=$(BASE)/.local/share/fonts
MISE_BIN=$(HOME)/.local/bin/mise
JETBRAINS_FONT_PACKAGE=JetBrainsMono
JETBRAINS_FONT_SUBFAMILY=JetBrainsMonoNLNerdFontMono
JETBRAINS_FONT_STYLES=Regular,Bold,Italic,BoldItalic

zinit_dir = $(HOME)/.zinit
zinit_script = $(zinit_dir)/bin/zinit.zsh

# List of packages to install (one per line for readability)
APT_PACKAGES_CORE= \
	git \
	ca-certificates \
	fontconfig \
	unzip \
	tmux \
	zsh \
	fd-find \
	ncdu \
	curl \
	btop \
	jq \
	stow \
	ripgrep

APT_PACKAGES_OPTIONAL= \
	lazygit \
	duf

all: base setup

install: all
install-help:
	@"$(BASE)/install" --help

# Pass section names literally through the shell, including quotes.
install-%: force-install-section
	@"$(BASE)/install" --section '$(subst ','"'"',$*)'

force-install-section:

base: packages | $(zinit_script)

mise: $(MISE_BIN)

setup:
	@git submodule update --init -- .config/tmux/plugins/catppuccin/tmux
	@./install

update-fonts:
	@echo "=========================="
	@echo "Syncing JetBrainsMonoNL Nerd Font (Mono) into dotfiles repo"
	@set -eu; \
	  DEST="$(DOTFILES_FONTS_DIR)"; \
	  mkdir -p "$$DEST"; \
	  USER_FONTS_DIR="$$DEST" FONT_CACHE_DIR="$$HOME/.local/share/fonts" FONT_CACHE_QUIET=1 \
	    "$(FONT_INSTALLER)" "$(JETBRAINS_FONT_PACKAGE)" "$(JETBRAINS_FONT_SUBFAMILY)" "$(JETBRAINS_FONT_STYLES)";
	@echo "=========================="

$(MISE_BIN):
	@echo "=========================="
	@echo "Installing mise"
	@set -eu; \
	  installer=$$(mktemp); \
	  trap 'rm -f "$$installer"' 0 HUP INT TERM; \
	  curl -fsSL "https://github.com/jdx/mise/releases/download/$(MISE_VERSION)/install.sh" -o "$$installer"; \
	  printf '%s  %s\n' "$(MISE_INSTALLER_SHA256)" "$$installer" | sha256sum -c -; \
	  MISE_VERSION="$(MISE_VERSION)" MISE_INSTALL_PATH="$(MISE_BIN)" sh "$$installer"
	@echo "=========================="

$(zinit_script): | packages
	@echo "=========================="
	@echo "Installing zinit"
	mkdir -p $(zinit_dir)
	chmod g-rwX $(zinit_dir)
	@if [ -e "$(zinit_dir)/bin" ] && [ ! -d "$(zinit_dir)/bin/.git" ]; then \
		echo "Error: $(zinit_dir)/bin exists but is not a git repo; please remove it and re-run."; \
		exit 1; \
	fi
	@if [ ! -d "$(zinit_dir)/bin/.git" ]; then \
		git clone https://github.com/zdharma-continuum/zinit.git $(zinit_dir)/bin; \
	fi
	cd $(zinit_dir)/bin ; git reset --hard $(ZINIT_COMMIT_SHA)
	@echo "=========================="

packages:
	@set -eu; \
	arch=$$(dpkg --print-architecture); \
	status=$$(dpkg-query -W -f='$${Package} $${Architecture} $${db:Status-Status} $${db:Status-Eflag} $${Version}\n'); \
	installed=$$(printf '%s\n' "$$status" | awk -v arch="$$arch" \
		-v managed=" $(strip $(APT_PACKAGES_CORE) $(APT_PACKAGES_OPTIONAL)) neovim vim " '\
		($$2 != arch && $$2 != "all") || !index(managed, " " $$1 " ") { next } \
		$$4 == "reinstreq" { \
			printf "Error: APT package %s requires reinstallation.\n", $$1 > "/dev/stderr"; \
			exit 1; \
		} \
		$$3 == "installed" && $$4 == "ok" { print $$1, $$5 }'); \
	candidate() { \
		policy=$$(LC_ALL=C apt-cache policy "$$1:$$arch") || return $$?; \
		printf '%s\n' "$$policy" | awk '$$1 == "Candidate:" && $$2 != "(none)" { print $$2 }'; \
	}; \
	available=; \
	for package in $(APT_PACKAGES_OPTIONAL); do \
		version=$$(candidate "$$package"); \
		case "$$version" in \
			'') printf 'Skipping optional APT package %s (no candidate)\n' "$$package" ;; \
			*) available="$$available $$package" ;; \
		esac; \
	done; \
	version=$$(printf '%s\n' "$$installed" | awk '$$1 == "neovim" { print $$2 }'); \
	[ -n "$$version" ] || version=$$(candidate neovim); \
	editor=vim; \
	if [ -z "$$version" ]; then \
		echo "Neovim not found in APT. Using Vim."; \
	elif dpkg --compare-versions "$$version" ge "0.11.3"; then \
		editor=neovim; \
	else \
		compare_status=$$?; \
		[ "$$compare_status" -eq 1 ] || exit "$$compare_status"; \
		echo "Neovim version $$version is too old (< 0.11.3). Using Vim."; \
	fi; \
	names=$$(printf '%s\n' "$$installed" | awk 'NF { printf " %s", $$1 }'); \
	set --; \
	for package in $(APT_PACKAGES_CORE) $$available "$$editor"; do \
		case "$$names " in \
			*" $$package "*) ;; \
			*) set -- "$$@" "$$package:$$arch" ;; \
		esac; \
	done; \
	if [ "$$#" -gt 0 ]; then \
		printf 'Installing APT packages: %s\n' "$$*"; \
		sudo apt-get install -y --no-install-recommends "$$@"; \
	fi

zinit_update:
	echo "Remember to update root also"
	zinit update

completions:
	@"$(BASE)/bin/update-shell-completions"

test:
	@for test in "$(BASE)"/tests/*_test.zsh; do zsh "$$test" || exit $$?; done
	@/usr/bin/python3 -m unittest discover -f -s "$(BASE)/tests" -p '*_test.py'
	@if [ -d "$(BASE)/prv/tests" ]; then \
		for test in "$(BASE)"/prv/tests/*_test.zsh; do \
			[ -f "$$test" ] || continue; zsh "$$test" || exit $$?; \
		done; \
		/usr/bin/python3 -m unittest discover -f -s "$(BASE)/prv/tests" -p '*_test.py'; \
	fi

doctor:
	@"$(HEALTHCHECK)" doctor

verify:
	@"$(HEALTHCHECK)" verify

# Refresh the private package through the installer's profile and Stow checks.
skills: install-private
