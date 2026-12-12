"""Diagnostic de performance local LAG Inc. (Chrome + MySQL).
À exécuter uniquement via python manage.py test test_performance_lag.
Les données sont synthétiques et confinées à la base de test Django.
"""
import csv
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from time import perf_counter

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connection, connections
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from comptes.models import Role, Utilisateur
from projets.models import Projet, Tache, Affectation
from temps.models import FeuilleTemps, SaisieTemps


class PerformanceLAG(StaticLiveServerTestCase):
    def test_mesures(self):
        from playwright.sync_api import sync_playwright

        # Garde-fou : ne jamais peupler la base de travail habituelle.
        if connection.vendor != 'mysql' or not str(connection.settings_dict['NAME']).startswith('test_'):
            self.fail('Ce diagnostic exige une base MySQL temporaire test_* créée par Django.')
        self.assertEqual(SaisieTemps.objects.count(), 0, 'La base de test doit être vide.')
        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())
        year, week = monday.isocalendar()[:2]
        now = timezone.now()
        roles = {code: Role.objects.get_or_create(code_role=code)[0] for code in (Role.Code.GESTIONNAIRE, Role.Code.DEVELOPPEUR)}
        manager = Utilisateur.objects.create_user('perf-manager@example.invalid', role=roles[Role.Code.GESTIONNAIRE], first_name='Gestionnaire', last_name='Performance')
        developers = []
        for i in range(20):
            developers.append(Utilisateur.objects.create_user(f'perf-dev-{i:02}@example.invalid', role=roles[Role.Code.DEVELOPPEUR], first_name=f'Dev{i:02}', last_name='Performance'))
        projects = [Projet.objects.create(code_projet=f'PERF-{i:02}', titre=f'Projet performance {i:02}', gestionnaire=manager, heures_estimees_totales=3000, date_debut=monday-timedelta(weeks=20), date_echeance=monday+timedelta(weeks=4)) for i in range(5)]
        tasks = [[Tache.objects.create(projet=p, nom_tache=f'Tache {j:02}', statut_tache=Tache.Statut.ACTIVE, heures_estimees=300) for j in range(10)] for p in projects]
        extra = Tache.objects.create(projet=projects[0], nom_tache='Saisie de performance', statut_tache=Tache.Statut.ACTIVE, heures_estimees=100)
        Affectation.objects.bulk_create([Affectation(utilisateur=d, tache=tasks[j][i%10]) for i,d in enumerate(developers) for j in range(5)] + [Affectation(utilisateur=developers[0], tache=extra)])
        # 20 semaines historiques (19 x 5 jours + 4 jours), et 1 jour courant.
        # 20 développeurs x 5 projets x (95 + 4 + 1) = 10 000 saisies.
        sheets = []
        for offset in range(20, -1, -1):
            start = monday - timedelta(weeks=offset)
            y,w = start.isocalendar()[:2]
            for i,d in enumerate(developers):
                for p in projects:
                    current = offset == 0
                    state = (FeuilleTemps.Statut.BROUILLON if i == 0 else FeuilleTemps.Statut.SOUMISE) if current else FeuilleTemps.Statut.APPROUVEE
                    historical_stamp = timezone.make_aware(__import__('datetime').datetime.combine(start+timedelta(days=6), __import__('datetime').time(12)))
                    sheets.append(FeuilleTemps(employe=d, projet=p, annee=y, semaine_numero=w, statut=state, approbateur=None if current else manager, date_soumission=(None if state == FeuilleTemps.Statut.BROUILLON else now if current else historical_stamp), date_decision=None if current else historical_stamp))
        FeuilleTemps.objects.bulk_create(sheets, batch_size=500)
        # MySQL ne renvoie pas toujours les clés après bulk_create : relire les objets.
        task_map = {(d.pk,p.pk):tasks[j][i%10].pk for i,d in enumerate(developers) for j,p in enumerate(projects)}
        entries = []
        for f in FeuilleTemps.objects.all().iterator():
            start = date.fromisocalendar(f.annee,f.semaine_numero,1)
            offset = (monday-start).days//7
            for day in range(1 if offset == 0 else 4 if offset == 20 else 5):
                entries.append(SaisieTemps(feuille_id=f.pk,tache_id=task_map[(f.employe_id,f.projet_id)],date_saisie=start+timedelta(days=day),heures_travaillees=Decimal('1.50'),commentaire='Donnee synthetique'))
        SaisieTemps.objects.bulk_create(entries,batch_size=1000)
        self.assertEqual(SaisieTemps.objects.count(),10000)
        print(f'\nBase : {connection.settings_dict["NAME"]} | 10 000 saisies | semaine {year}-{week:02}',flush=True)
        review = list(FeuilleTemps.objects.filter(annee=year,semaine_numero=week,statut=FeuilleTemps.Statut.SOUMISE).order_by('pk')[:6])
        self.assertEqual(len(review),6)
        samples = {}
        output = Path('resultats_performance.csv')
        summary = Path('bilan_performance.csv')
        if summary.exists():
            # Ne pas écraser un ancien bilan : arrêter avant les mesures.
            self.fail('Renommer ou déplacer bilan_performance.csv avant de relancer.')
        def fmt(n): return f'{n:.6f}'.replace('.',',')
        def login_cookie(user):
            c = Client(); c.force_login(user)
            return c.cookies[settings.SESSION_COOKIE_NAME].value
        dev_cookie = login_cookie(developers[0])
        mgr_cookie = login_cookie(manager)
        def session(browser, cookie):
            ctx = browser.new_context(viewport={'width':1440,'height':900}, locale='fr-CA')
            ctx.add_cookies([{'name':settings.SESSION_COOKIE_NAME,'value':cookie,'url':self.live_server_url}])
            return ctx, ctx.new_page()
        def url(name,*args): return self.live_server_url+reverse(name,args=args)
        def go(page,name,*args):
            response = page.goto(url(name,*args),wait_until='load')
            self.assertIsNotNone(response); self.assertEqual(response.status,200)
        def click(page,locator,heading):
            with page.expect_navigation(wait_until='load') as event:
                locator.click()
            response=event.value
            self.assertIsNotNone(response); self.assertEqual(response.status,200)
            page.get_by_role('heading',name=heading,exact=True).wait_for(state='visible')
        def nav(page,label,heading):
            click(page,page.locator('nav.lag-onglets').get_by_role('link',name=label,exact=True),heading)
        # Playwright sync utilise une boucle asynchrone dans le thread appelant.
        # Les vérifications ORM après les actions navigateur s'exécutent dans
        # un autre thread, avec sa propre connexion MySQL, hors chronométrage.
        def check_and_reset_saisie():
            new = SaisieTemps.objects.filter(tache_id=extra.pk, feuille__employe_id=developers[0].pk, date_saisie=today, heures_travaillees=Decimal('1.00'))
            self.assertEqual(new.count(), 1)
            self.assertEqual(SaisieTemps.objects.count(), 10001)
            new.delete()
            self.assertEqual(SaisieTemps.objects.count(), 10000)
        def check_approval(pk):
            self.assertEqual(FeuilleTemps.objects.get(pk=pk).statut, FeuilleTemps.Statut.APPROUVEE)
        def db_work(fn, *args):
            try:
                return fn(*args)
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as executor, output.open('x',encoding='utf-8-sig',newline='') as file:
            def check_db(fn, *args):
                return executor.submit(db_work, fn, *args).result()
            writer=csv.writer(file,delimiter=';');writer.writerow(['exigence','operation','essai','secondes'])
            def measure(code,operation,i,action):
                start=perf_counter();action();elapsed=perf_counter()-start
                if i:
                    samples.setdefault((code,operation),[]).append(elapsed)
                    writer.writerow([code,operation,i,fmt(elapsed)]);file.flush()
                    print(f'{code} | {operation} | {i}/5 : {elapsed:.3f} s',flush=True)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=True)
                print(f'Chrome {browser.version}',flush=True)
                devctx,dev=session(browser,dev_cookie); mgrctx,mgr=session(browser,mgr_cookie)
                dev.set_default_timeout(30000);mgr.set_default_timeout(30000)
                for i in range(6): # essai 0 : échauffement non comptabilisé
                    go(dev,'taches_liste')
                    measure('ENF-PERF-02','Afficher feuille courante',i,lambda:nav(dev,'Feuille de temps','Feuille de temps'))
                    field=dev.locator(f'#h-{extra.pk}-{today.isoformat()}');field.fill('1,00')
                    # La note peut être masquée dans la bulle ; la remplir hors chronométrage.
                    dev.locator(f'#n-{extra.pk}-{today.isoformat()}').evaluate("e => { e.value = 'Essai de performance'; e.dispatchEvent(new Event('input', {bubbles:true})); }")
                    save=dev.locator('#formulaire-feuille .lag-feuille__pied button[type=submit]')
                    measure('ENF-PERF-01','Enregistrer saisie',i,lambda:click(dev,save,'Feuille de temps'))
                    check_db(check_and_reset_saisie)
                    measure('ENF-PERF-03','Afficher Mes taches',i,lambda:nav(dev,'Mes tâches','Mes tâches'))
                    go(mgr,'tableau_de_bord')
                    measure('ENF-PERF-04','Afficher liste a reviser',i,lambda:nav(mgr,'Approbations','Approbations'))
                    f=review[i]
                    link=mgr.locator(f'a.lag-file-revision__lien[href="{reverse("feuille_detail",args=[f.pk])}"]')
                    measure('ENF-PERF-04','Afficher detail feuille',i,lambda:click(mgr,link,'Approbations'))
                    mgr.locator('form[data-confirmer="dialogue-approuver"] button[type=submit]').click()
                    confirm=mgr.locator('#dialogue-approuver [data-confirmer-dialogue]')
                    measure('ENF-PERF-05','Confirmer approbation',i,lambda:click(mgr,confirm,'Approbations'))
                    check_db(check_approval, f.pk)
                    measure('ENF-PERF-06','Afficher tableau de bord',i,lambda:nav(mgr,'Tableau de bord','Tableau de bord'))
                devctx.close();mgrctx.close();browser.close()
        with summary.open('x',encoding='utf-8-sig',newline='') as file:
            writer=csv.writer(file,delimiter=';');writer.writerow(['exigence','operation','n','min_s','moyenne_s','max_s','seuil_s','resultat'])
            for (code,operation),values in sorted(samples.items()):
                self.assertEqual(len(values),5)
                result='OK' if max(values)<=2 else 'DEPASSEMENT'
                writer.writerow([code,operation,len(values),fmt(min(values)),fmt(statistics.mean(values)),fmt(max(values)),2,result])
                print(f'{code} | {operation} | max {max(values):.3f} s | {result}',flush=True)
        print('Rapports : resultats_performance.csv et bilan_performance.csv',flush=True)
