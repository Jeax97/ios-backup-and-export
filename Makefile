NAME    := iphone-toolkit
VERSION := 1.0.0

PREFIX  ?= $(HOME)/.local
DESTDIR ?=

BINDIR  := $(DESTDIR)$(PREFIX)/bin
LIBDIR  := $(DESTDIR)$(PREFIX)/lib/$(NAME)
APPDIR  := $(DESTDIR)$(PREFIX)/share/applications
ICONDIR := $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps
DOCDIR  := $(DESTDIR)$(PREFIX)/share/doc/$(NAME)

SCRIPTS := iphone-backup iphone-explore iphone-gui iphone-mount iphone-whatsapp
LIBS    := iphonelib.py walib.py waserver.py

.PHONY: all install uninstall check dist clean screenshots

all:
	@echo "make install      install into $(PREFIX)"
	@echo "make uninstall    remove it again"
	@echo "make check        run the self-test against a generated demo backup"
	@echo "make dist         build dist/$(NAME)-$(VERSION).tar.gz"
	@echo "make screenshots  regenerate docs/screenshot-*.png"

install:
	install -d $(BINDIR) $(LIBDIR) $(LIBDIR)/whatsapp-web $(APPDIR) $(ICONDIR) $(DOCDIR)
	install -m 755 $(SCRIPTS) $(BINDIR)/
	install -m 644 $(LIBS) $(LIBDIR)/
	install -m 644 whatsapp-web/* $(LIBDIR)/whatsapp-web/
	install -m 644 iphone-toolkit.svg $(ICONDIR)/
	install -m 644 iphone-backup.desktop $(APPDIR)/
	install -m 644 README.md LICENSE $(DOCDIR)/
	@echo
	@echo "installed to $(PREFIX). Launch 'iPhone Backup' from the app menu, or run iphone-gui."
	@case ":$$PATH:" in *":$(PREFIX)/bin:"*) ;; \
	  *) echo "note: $(PREFIX)/bin is not on PATH (fish: fish_add_path $(PREFIX)/bin)" ;; esac

uninstall:
	rm -f $(addprefix $(BINDIR)/,$(SCRIPTS))
	rm -rf $(LIBDIR) $(DOCDIR)
	rm -f $(ICONDIR)/iphone-toolkit.svg $(APPDIR)/iphone-backup.desktop
	@echo "removed (config in ~/.config/iphone-backup and your backups were left alone)"

check:
	./tools/selftest.sh

screenshots:
	./tools/make-screenshots.py

dist: clean
	install -d dist/$(NAME)-$(VERSION)
	cp -r $(SCRIPTS) $(LIBS) whatsapp-web iphone-toolkit.svg iphone-backup.desktop \
	      Makefile PKGBUILD README.md LICENSE CHANGELOG.md install.sh tools docs \
	      dist/$(NAME)-$(VERSION)/
	tar -C dist -czf dist/$(NAME)-$(VERSION).tar.gz $(NAME)-$(VERSION)
	rm -rf dist/$(NAME)-$(VERSION)
	@cd dist && sha256sum $(NAME)-$(VERSION).tar.gz | tee $(NAME)-$(VERSION).tar.gz.sha256

clean:
	rm -rf dist
